"""Authenticated streaming encryption, bound to a single render job and direction."""
import os,sys,pathlib,base64
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
def transform(mode,src,dst,job,direction,key):
    src=pathlib.Path(src);dst=pathlib.Path(dst);tmp=dst.with_name(dst.name+".partial")
    aad=("maather-render-v1:"+job+":"+direction).encode()
    try:
        with src.open("rb") as i,tmp.open("wb") as o:
            if mode=="encrypt":
                nonce=os.urandom(12);o.write(nonce);c=Cipher(algorithms.AES(key),modes.GCM(nonce)).encryptor()
            else:
                if src.stat().st_size<28:raise ValueError("Invalid encrypted payload")
                nonce=i.read(12);i.seek(-16,2);tag=i.read(16);i.seek(12)
                c=Cipher(algorithms.AES(key),modes.GCM(nonce,tag)).decryptor()
            c.authenticate_additional_data(aad)
            remaining=src.stat().st_size if mode=="encrypt" else src.stat().st_size-28
            while remaining:
                chunk=i.read(min(1024*1024,remaining))
                if not chunk:raise ValueError("Truncated payload")
                remaining-=len(chunk);o.write(c.update(chunk))
            o.write(c.finalize())
            if mode=="encrypt":o.write(c.tag)
        tmp.chmod(0o600);os.replace(tmp,dst)
    finally:
        tmp.unlink(missing_ok=True)
if __name__=="__main__":
    mode,src,dst,job,direction=sys.argv[1:]
    if mode not in ("encrypt","decrypt") or direction not in ("input","output"):raise SystemExit("Invalid operation")
    key=base64.b64decode(os.environ["RENDER_KEY"],validate=True)
    if len(key)!=32:raise SystemExit("Invalid key")
    transform(mode,src,dst,job,direction,key)
