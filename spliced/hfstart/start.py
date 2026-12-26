"""Started by npx, which has put the HyperFrames it was asked for first on the PATH: runs that one in a film's folder (hfcli.argv).

  start.py <folder> <hyperframes' own arguments>
"""
import os, shutil, sys

exe = shutil.which("hyperframes")
if not exe:
    sys.exit("npx brought no hyperframes")
if sys.argv[1]:
    os.chdir(sys.argv[1])
os.execv(exe, [exe, *sys.argv[2:]])
