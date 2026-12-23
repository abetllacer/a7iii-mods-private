import base64, hashlib, pathlib, sys
here = pathlib.Path(__file__).resolve().parent
data = base64.b64decode((here/'launcher.webp.b64').read_text().strip(), validate=True)
if hashlib.sha256(data).hexdigest() != '4df48e4bc6cc141160b1e20991666e76a1bdbc441c32bb0b8f025d9c19ca84aa':
    raise ValueError('Launcher artwork checksum mismatch')
out=pathlib.Path(sys.argv[1])/'drawable-nodpi'
out.mkdir(parents=True,exist_ok=True)
(out/'ic_launcher.webp').write_bytes(data)
