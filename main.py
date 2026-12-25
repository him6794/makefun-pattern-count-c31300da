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
    distinct = set()
    needed = set()
    for _p in patterns:
        if 0 < len(_p) <= n: needed.update(_p)
    CHUNK = 65536
    for start in range(0, n, CHUNK):
        chunk = text[start:start + CHUNK]
        distinct.update(set(chunk))
        shift = n - (start + len(chunk))
        if chunk.isascii():
            # C-speed per-letter masks: translate letter byte -> '1',
            # others -> '0', then int(..., 2) puts position j at bit
            # (len(chunk)-1-j), matching the loop version. Encode the
            # chunk once and reuse the per-char table.
            cb = chunk.encode('ascii')
            for ch in set(chunk) & needed:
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
                if ch in needed:
                    cm[ch] = cm.get(ch, 0) | (1 << (len(chunk) - 1 - j))
            for ch, bits in cm.items():
                masks[ch] = masks.get(ch, 0) | (bits << shift)
    # bit (n-1-i) corresponds to text position i; shifting a letter mask
    # left by the pattern offset aligns position i+j with i.
    trie = {}  # char -> node dict; node may hold '__term__' -> list of pattern indices
    seen = {}
    out = [0] * len(patterns)
    # Hybrid: on varied alphabets (>=5 distinct letters) a long pattern
    # is far cheaper with a C find-loop than with big-int ANDs over the
    # whole text (review cycle 111: 1.735s -> 0.022s on a random 2M
    # text). Small alphabets keep the trie (find-loop loses there).
    _long = [p for p in dict.fromkeys(patterns) if len(p) > 64 and len(p) <= n]
    use_find = bool(_long) and len(distinct) >= 5
    _find = text.find
    for idx, pat in enumerate(patterns):
        if len(pat) > n:
            out[idx] = 0
            seen[pat] = 0
            continue
        if pat in seen:
            out[idx] = seen[pat]
            continue
        if use_find and len(pat) > 16:
            cnt = 0
            s = _find(pat)
            while s >= 0:
                cnt += 1
                s = _find(pat, s + 1)
            out[idx] = cnt
            seen[pat] = cnt
            continue
        node = trie
        for ch in pat:
            node = node.setdefault(ch, {})
        node.setdefault('__term__', []).append(idx)
    stack = [(trie, None, 0)]
    while stack:
        node, m, depth = stack.pop()
        terms = node.get('__term__')
        if terms is not None:
            cnt = m.bit_count() if m else 0
            for idx in terms:
                out[idx] = cnt
                seen[patterns[idx]] = cnt
        if m == 0:
            continue
        for ch, child in node.items():
            if ch == '__term__':
                continue
            lm = masks.get(ch)
            if lm:
                stack.append((child, (m & (lm << depth)) if m else (lm << depth), depth + 1))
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
