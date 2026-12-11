"""Extract the font program from an EOT (Embedded OpenType) blob, if it is not MTX-compressed."""
import sys, zipfile, struct
src, member, out = sys.argv[1], sys.argv[2], sys.argv[3]
b = zipfile.ZipFile(src).read(member)
eot_size, data_size, version, flags = struct.unpack('<IIII', b[:16])
assert eot_size == len(b), 'not an EOT blob'
data = bytearray(b[eot_size - data_size:])
if flags & 0x4:
    sys.exit(f'{member}: MTX-compressed (flags {flags:#x}); cannot extract without a decoder')
if flags & 0x10000000:
    data = bytearray(x ^ 0x50 for x in data)
tag = bytes(data[:4])
assert tag in (b'\x00\x01\x00\x00', b'OTTO', b'true'), f'unexpected font header {tag!r}'
open(out, 'wb').write(data)
print(f'{member}: version {version:#x}, flags {flags:#x}, font {len(data)} bytes, header {tag!r} -> {out}')
