"""The stand-in's command: says what it was given, the project Spliced's own paths module found, and the environment."""
import os, sys

if os.environ.get("SPLICED_PROJECT"):
    import paths   # Spliced's own module, by its plain name
    print("project", paths.NAME)
print("args", " ".join(sys.argv[1:]))
print("environ", os.environ.get("STANDIN_ENVIRON", ""))
