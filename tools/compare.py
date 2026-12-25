import sys,hashlib,subprocess,pathlib
exe,pck,ref=sys.argv[1:]
lines=pathlib.Path(ref).read_text().splitlines()
if not lines:
    sys.exit('No reference hashes')
for line in lines:
    name,index,digest=line.split()
    data=subprocess.check_output([exe,'rgba',pck,'DATA/MENUS/'+name,index])
    if hashlib.sha256(data).hexdigest().upper()!=digest:
        sys.exit(f'Mismatch: {name} frame {index}')
print(f'{len(lines)} RGBA hashes match CMDT')