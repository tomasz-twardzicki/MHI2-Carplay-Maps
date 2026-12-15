"""Fill the SWDL hashes of a toolbox-style SD card (same scheme as the MQB toolbox's update-hashes.py).

  python3 hash_card.py fill  <card>   # writes hashes.txt and the metainfo2.txt values
  python3 hash_card.py check <card>   # exits 1 if any value in metainfo2.txt is wrong
"""
import hashlib, re, sys
from pathlib import Path

CHUNK = 524288


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def hashes_txt(d):
    """hashes.txt for a final-script dir, and the dir size the metainfo [..\\Dir] block carries."""
    out, size = [], 0
    for f in sorted(p for p in d.rglob('*') if p.is_file() and p.name != 'hashes.txt'):
        b = f.read_bytes()
        assert len(b) <= CHUNK, f  # shortcut: single-chunk files only; add CheckSumSize/CheckSumN when needed
        size += len(b)
        out.append(f'FileName = "{f.relative_to(d).as_posix()}"\nFileSize = "{len(b)}"\nCheckSum = "{sha1(b)}"\n')
    text = '\n'.join(out).encode()
    return text, size + len(text)


def expected(card, meta):
    """(section, key) -> value, plus hashes.txt files to write."""
    want, files = {}, {}
    common = meta.split('[Signature]', 1)[1]
    final = re.search(r'^FinalScript = "\./(.+?)"', common, re.M).group(1)
    fdir = card / Path(final).parent
    text, size = hashes_txt(fdir)
    files[fdir / 'hashes.txt'] = text
    want[('common', 'FinalScriptChecksum')] = sha1((card / final).read_bytes())
    dsec = str(Path(final).parent).replace('/', '\\') + '\\Dir'
    want[(dsec, 'CheckSum')] = sha1(text).upper()
    want[(dsec, 'FileSize')] = str(size)
    for sec, body in re.findall(r'^\[([^\]]+\\File)\]\r?\n(.*?)(?=^\[|\Z)', common, re.M | re.S):
        src = re.search(r'^Source = "(.+?)"', body, re.M).group(1)
        f = (card / sec.replace('\\', '/')).parent / src
        b = f.resolve().read_bytes()
        assert len(b) <= CHUNK, f
        want[(sec, 'CheckSum')] = sha1(b).upper()
        want[(sec, 'FileSize')] = str(len(b))
    return want, files


def apply(meta, want):
    head, tail = meta.split('[Signature]', 1)
    for (sec, key), val in want.items():
        name = '[common]' if sec == 'common' else f'[{sec}]'
        # the second [common] (after [Signature]) is ours; the donor one stays untouched
        i = tail.index('\n' + name) + 1
        j = tail.find('\n[', i + 1)
        j = len(tail) if j < 0 else j
        block, n = re.subn(rf'^{key} = ".*?"', f'{key} = "{val}"', tail[i:j], count=1, flags=re.M)
        assert n == 1, (sec, key)
        tail = tail[:i] + block + tail[j:]
    return head + '[Signature]' + tail


def current(meta, sec, key):
    tail = meta.split('[Signature]', 1)[1]
    name = '[common]' if sec == 'common' else f'[{sec}]'
    i = tail.index('\n' + name) + 1
    j = tail.find('\n[', i + 1)
    return re.search(rf'^{key} = "(.*?)"', tail[i:j if j > 0 else None], re.M).group(1)


def main():
    mode, card = sys.argv[1], Path(sys.argv[2])
    mp = card / 'metainfo2.txt'
    meta = mp.read_bytes().decode()
    want, files = expected(card, meta)
    if mode == 'fill':
        for p, b in files.items():
            p.write_bytes(b)
        want, _ = expected(card, meta)
        mp.write_bytes(apply(meta, want).encode())
        meta = mp.read_bytes().decode()
    bad = [(s, k, v, current(meta, s, k)) for (s, k), v in want.items() if current(meta, s, k).lower() != v.lower()]
    for b in bad:
        print('MISMATCH', *b)
    print('HASH_CARD_OK' if not bad else 'HASH_CARD_BAD')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
