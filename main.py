import os

# Per-char translate tables (byte -> '1' for the char, '0' else), built once.
_TABLES = {}

def count_patterns(text, patterns):
    """Count overlapping occurrences of each pattern in text.
    Big-int method: one bitmask per letter over text positions; a
    pattern's occurrence mask is the AND of its letters' masks, each
    shifted by its offset. Counts are the popcounts of the result."""
    n = len(text)
    if n == 0:
        return [0] * len(patterns)
    # Build per-letter bitmasks in 64 KiB chunks (bit (n-1-i) marks
    # text position i). Chunk masks are built in a plain loop, then
    # shifted into the global mask with one big-int shift per letter.
    masks = {}
    CHUNK = 65536
    for start in range(0, n, CHUNK):
        chunk = text[start:start + CHUNK]
        shift = n - (start + len(chunk))
        if chunk.isascii():
            # C-speed per-letter masks: translate letter byte -> '1',
            # others -> '0', then int(..., 2) puts position j at bit
            # (len(chunk)-1-j), matching the loop version. Encode the
            # chunk once and reuse the per-char table.
            cb = chunk.encode('ascii')
            for ch in set(chunk):
                tbl = _TABLES.get(ch)
                if tbl is None:
                    full = bytearray(b'0' * 256)
                    full[ord(ch)] = ord('1')
                    tbl = bytes(full)
                    _TABLES[ch] = tbl
                bits = int(cb.translate(tbl), 2)
                masks[ch] = masks.get(ch, 0) | (bits << shift)
        else:
            cm = {}
            for j, ch in enumerate(chunk):
                cm[ch] = cm.get(ch, 0) | (1 << (len(chunk) - 1 - j))
            for ch, bits in cm.items():
                masks[ch] = masks.get(ch, 0) | (bits << shift)
    # bit (n-1-i) corresponds to text position i; shifting a letter mask
    # left by the pattern offset aligns position i+j with i.
    pop = {ch: m.bit_count() for ch, m in masks.items()}
    results = {}
    out = []
    for pat in patterns:
        if pat in results:
            out.append(results[pat])
            continue
        if len(pat) > n:
            results[pat] = 0
            out.append(0)
            continue
        m = None
        for j in sorted(range(len(pat)), key=lambda j: pop.get(pat[j], 0)):
            lm = masks.get(pat[j], 0)
            if not lm:
                m = 0
                break
            if m is None:
                m = lm << j
            else:
                m &= lm << j
            if not m:
                break
        cnt = m.bit_count() if m else 0
        results[pat] = cnt
        out.append(cnt)
    return out

def main():
    in_dir = os.environ.get('MAKEFUN_INPUT_DIR') or '/input'
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    name = None
    for fn in os.listdir(in_dir):
        if fn.endswith('.in'):
            name = fn
            break
    if name is None:
        return
    with open(os.path.join(in_dir, name), 'r', encoding='utf-8') as f:
        lines = f.read().splitlines()
    text = lines[0][len('text = "'):-1]
    pat_line = lines[1][len('patterns = ['):-1]
    patterns = [p[1:-1] for p in pat_line.split(', ')] if pat_line else []
    counts = count_patterns(text, patterns)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + '.out'), 'w') as f:
        f.write('\n'.join(str(c) for c in counts) + '\n')

if __name__ == '__main__':
    main()
