"""Minimal C3D parameter-section reader for Kinarm / Dexterit-E trial files.

Reads only the parameter section (groups such as TRIAL, EVENTS,
EVENT_DEFINITIONS), which is all the behavioural analysis needs. It is
tolerant of Dexterit-E's typed parameters (e.g. ANALOG:OFFSET stored as
float), which make the `ezc3d` and `c3d` Python packages refuse these files.
Intel (little-endian) files only, which is what Dexterit-E writes.

Usage:
    from c3dparams import read_params
    P = read_params('raw/01_05_02.c3d')
    P['TRIAL']['TP'][0]          -> trial-protocol row of this trial
    P['EVENTS']['LABELS']        -> event names (NUL-padded, use events())
"""
import struct
import sys


def read_params(path):
    with open(path, 'rb') as f:
        hdr = f.read(512)
        pblock = hdr[0]
        f.seek((pblock - 1) * 512)
        data = f.read()
    groups, params = {}, {}
    pos = 4
    while pos + 2 <= len(data):
        nchar = struct.unpack('b', data[pos:pos + 1])[0]
        gid = struct.unpack('b', data[pos + 1:pos + 2])[0]
        if nchar == 0:
            break
        name = data[pos + 2:pos + 2 + abs(nchar)].decode('latin1')
        p = pos + 2 + abs(nchar)
        nxt = struct.unpack('<h', data[p:p + 2])[0]
        start_next = p + nxt
        p += 2
        if gid < 0:
            groups[-gid] = name
        else:
            dtype = struct.unpack('b', data[p:p + 1])[0]
            ndim = data[p + 1]
            dims = list(data[p + 2:p + 2 + ndim])
            p += 2 + ndim
            n = 1
            for d in dims:
                n *= d
            raw = data[p:p + abs(dtype) * n]
            if dtype == -1:
                txt = raw.decode('latin1')
                if len(dims) >= 2:
                    w = dims[0]
                    val = [txt[i * w:(i + 1) * w] for i in range(n // w)] if w else []
                else:
                    val = txt
            elif dtype == 1:
                val = list(struct.unpack('<%db' % n, raw))
            elif dtype == 2:
                val = list(struct.unpack('<%dh' % n, raw))
            elif dtype == 4:
                val = list(struct.unpack('<%df' % n, raw))
            else:
                val = raw
            params.setdefault(gid, {})[name] = val
        if nxt == 0:
            break
        pos = start_next
    return {groups.get(g, str(g)): v for g, v in params.items()}


def events(P):
    """Dict label -> time (s) for the events used in this trial."""
    E = P.get('EVENTS', {})
    used = E.get('USED', [0])[0]
    labels = [l.replace('\x00', '').strip() for l in E.get('LABELS', [])][:used]
    times = E.get('TIMES', [])[:used]
    return dict(zip(labels, times))


if __name__ == '__main__':
    P = read_params(sys.argv[1])
    for g, ps in P.items():
        for k, v in ps.items():
            s = repr(v)
            print('%s.%s = %s' % (g, k, s[:160]))


def read_frames(path):
    """Frame data of a Dexterit-E trial: (points, analog, labels).

    points: float32 array (frames, n_points, 4) = x, y, z, residual, in the
            units of POINT:UNITS (m), global Kinarm coordinates, POINT:RATE Hz.
    analog: float32 array (frames, n_channels), first analog sample of each
            frame (Dexterit-E writes one analog sample per frame).
    labels: dict with 'points' and 'analog' channel names (NUL stripped).
    Only the float (POINT:SCALE < 0) layout Dexterit-E writes is handled.
    """
    import numpy as np
    P = read_params(path)
    with open(path, 'rb') as f:
        hdr = f.read(512)
        w = struct.unpack('<256H', hdr)
        n_pts, first, last, start_block, a_per_frame = w[1], w[3], w[4], w[8], w[9]
        n_ach = P['ANALOG']['USED'][0] if a_per_frame else 0
        n_fr = last - first + 1
        per = n_pts * 4 + a_per_frame * n_ach
        f.seek((start_block - 1) * 512)
        raw = f.read(per * 4 * n_fr)
    arr = np.frombuffer(raw, dtype='<f4').reshape(n_fr, per)
    points = arr[:, :n_pts * 4].reshape(n_fr, n_pts, 4)
    analog = arr[:, n_pts * 4:].reshape(n_fr, a_per_frame, n_ach)[:, 0, :] if n_ach else arr[:, :0]
    strip = lambda ls: [l.replace('\x00', '').strip() for l in ls]
    labels = {'points': strip(P['POINT']['LABELS'])[:n_pts],
              'analog': strip(P['ANALOG']['LABELS'])[:n_ach]}
    return points, analog, labels
