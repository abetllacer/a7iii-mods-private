"""Package only the validated live repo bundle and existing PMCA protocol data."""
import ast, hashlib, json, pathlib, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
def literal_assignment(path, name):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f'Missing {name} in {path}')
manifest = json.loads((ROOT/'manifest.json').read_text())
assert manifest['target'] == 'ILCE-7M3' and manifest['firmware'] == '4.04'
pins = literal_assignment(ROOT/'run_a7m3_ram_test.py', 'PINNED_FILES')
lines = ['target=ILCE-7M3', 'firmware=4.04']
for name in ('MLV2.TAR','libJit.so'):
    size, sha = pins[name]
    entry = manifest['files'][name]
    data = (ROOT/name).read_bytes()
    if (size, sha) != (entry['bytes'], entry['sha256']) or (len(data), hashlib.sha256(data).hexdigest()) != (size, sha):
        raise ValueError(f'Bundle verification failed: {name}')
    (OUT/name).write_bytes(data)
    lines += [f'{name}.bytes={size}', f'{name}.sha256={sha}']
(OUT/'pack.properties').write_text('\n'.join(lines)+'\n')
shutil.copyfile(ROOT/'manifest.json', OUT/'manifest.json')
for kind in ('Sha1','Sha256'):
    keys = literal_assignment(ROOT/'pmca/usb/constants.py', 'senserKeys'+kind)
    if len(keys) != 3: raise ValueError('Unexpected PMCA key count')
    for index,key in enumerate(keys):
        (OUT/f'{kind}_{index}.bin').write_bytes(key)
# Preserve upstream license notices if present.
for source in (ROOT/'pmca'/'LICENSE', ROOT/'LICENSE', ROOT/'LICENSE.md'):
    if source.is_file():
        shutil.copyfile(source, OUT/('license-'+source.parent.name+'-'+source.name))
print('Verified pack and prepared Android assets.')
