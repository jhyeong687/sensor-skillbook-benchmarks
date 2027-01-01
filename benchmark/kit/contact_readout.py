"""Causal Panda contact readouts. The filters live on the sensor side only.

The medoid is a single observed matrix in the most recent control interval,
never an average across different times for different fingers or components.
Nothing here modifies the solver, judges, acquisition stream or replay data.
"""
from pathlib import Path
import numpy as np

RATE = 100
SAMPLES = 5
FORMATS = ('link_force', 'pad_force', 'optical')


def medoid_index(samples):
    """Return the last joint medoid in each [..., sample, link, xyz] batch."""
    a = np.asarray(samples, dtype=np.float64)
    if a.ndim < 3 or a.shape[-2:] not in ((3, 3), (2, 3)):
        raise ValueError('Expected samples of 2 or 3 local 3-vectors')
    if not 1 <= a.shape[-3] <= SAMPLES or not np.isfinite(a).all():
        raise ValueError('Expected 1..5 finite samples')
    delta = a[..., :, None, :, :] - a[..., None, :, :, :]
    distance = np.sqrt(np.sum(delta * delta, axis=(-1, -2)))
    # Sorted summation ensures identical sums for permuted distance lists.
    loss = np.sort(distance, axis=-1).sum(axis=-1)
    return a.shape[-3] - 1 - np.argmin(loss[..., ::-1], axis=-1)


def interval(rows, t):
    """Read a contiguous trailing 50 ms. A reset has one sample at t = 0."""
    end = round(float(t) * RATE)
    if end < 0 or abs(end / RATE - t) > 1.e-7:
        raise ValueError('Expected a nonnegative acquisition time at 100 Hz')
    first = max(0, end - SAMPLES + 1)
    window = [row for row in rows if first / RATE - 1.e-8 <= row[0] <= t + 1.e-8]
    if len(window) != end - first + 1 or any(
        abs(row[0] - i / RATE) > 1.e-7 for i, row in enumerate(window, first)
    ):
        raise ValueError('Missing, unordered or duplicated tactile samples')
    return window


class ContactReadout:
    def __init__(self, owner, kind):
        self.owner, self.kind = owner, kind

    def options(self, opts):
        if self.kind not in FORMATS or opts != {'format': self.kind}:
            raise ValueError('This tactile readout has a fixed time rule')
        if self.kind == 'optical' and self.owner.geometry != 'stock':
            raise ValueError('Optical geometry requires the stock Panda profile')

    def packet(self, t, now=None, **opts):
        self.options(opts)
        now = float(t if now is None else now)
        if now < t - 1.e-8:
            raise ValueError('Future tactile window')
        if self.kind == 'optical':
            from .optical import optical
            buf = self.owner.surface
            row = interval(buf.data, t)[-1]
            ts = round(row[0], 8)
            rgb, valid = optical(row[2], dict(buf.support)[ts])
            return dict(value=rgb, format='optical', source='Uncalibrated RGB relief of simulated pad overlap',
                        t_s=ts, age_s=round(now-ts, 8), sample_times_s=[ts], rate_hz=RATE,
                        select='latest', units='RGB8', layout='side,row(+V),column(+U),RGB',
                        sides=['L', 'R'], valid=valid.tolist(), cell_pitch_m=.0005,
                        convention='A false bit masks the entire pad. A valid flat pad is neutral gray. No force units.')
        link = self.kind == 'link_force'
        buf = self.owner.wrench if link else self.owner.pad_force
        window = interval(buf.data, t)
        x = np.stack([row[2][:, :3] for row in window]).astype('<f4', copy=False)
        if x.shape[1:] != ((3, 3) if link else (2, 3)):
            raise ValueError('Invalid force input')
        j = int(medoid_index(x))
        ts = round(window[j][0], 8)
        return dict(value=x[j].copy(), format=self.kind, units='N',
                    source='MuJoCo simulated contact resultants, includes mutual contact',
                    fields=['Fx', 'Fy', 'Fz'], layout='link,component',
                    links=['left_finger', 'right_finger', 'hand'] if link else ['left_pad', 'right_pad'],
                    axes=[['U', 'V', 'N'], ['U', 'V', 'N']] + ([['X', 'Y', 'Z']] if link else []),
                    convention='Local U,V,N axes aligned to the pad. Positive N points away from the other finger. Hand uses its body frame. Signed components. No pressure or partner labels.',
                    select='trailing_joint_medoid', rate_hz=RATE, local_window_samples=len(window),
                    window_first_s=round(window[0][0], 8), window_end_s=round(t, 8),
                    sample_times_s=[ts], t_s=ts, age_s=round(now-ts, 8))


class ContactArchive:
    """Host diagnostics only. Write complete pre-filter signals after shutdown."""
    def __init__(self):
        self.rows = []
        self.wrist = []

    def add(self, wrench, pad):
        t, _, q = wrench.data[-1]
        pt, _, p = pad.data[-1]
        if abs(t-pt) > 1.e-8 or abs(t-len(self.rows)/RATE) > 1.e-7:
            raise ValueError('Misaligned diagnostic series')
        self.rows.append((t, q[:, :3].copy(), p.copy()))
        v = getattr(wrench, 'last_wrist', None)
        if v is not None:
            self.wrist.append(np.asarray(v, dtype='<f4').copy())

    def save(self, directory):
        if not self.rows:
            return
        t, f, p = zip(*self.rows)
        path = Path(directory) / 'contact-raw.npz'
        with path.with_suffix('.tmp').open('wb') as fh:
            extra = {}
            if self.wrist:
                if len(self.wrist) != len(self.rows):
                    raise ValueError('Incomplete wrist diagnostic series')
                extra['wrist_force_N'] = np.stack(self.wrist)
            np.savez_compressed(fh, time_s=np.array(t), link_force_N=np.stack(f), pad_force_N=np.stack(p), **extra)
        path.with_suffix('.tmp').replace(path)
