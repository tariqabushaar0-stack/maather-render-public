"""Worker-side EP12 launcher; called only after full package validation."""
import pathlib,sys,runpy
root=pathlib.Path.cwd().resolve()
sys.path.insert(0,str(root))
import premium
from ep12_header import render_header
original=premium.header_png
premium.header_png=lambda sc:render_header(root,sc,original,premium)
premium.B.header_png=premium.header_png
from ep12_cinematic import install
install(root,premium)
sys.argv[0]=str(root/"build3.py")
runpy.run_path(str(root/"build3.py"),run_name="__main__")
