# Installed Skill Root

Use the absolute path of the active skill's `SKILL.md` from the harness's
skill metadata or from the file you opened to load this skill. In each
command, replace `/absolute/path/to/loaded/SKILL.md` with that path, quoted
for the shell. The command removes the filename and opens the co-shipped
helper in the adjacent `scripts/` directory.

If the loaded file's path is unknown, get it from the active skill entry
and open that file before running the helper. If you cannot identify it,
stop. Do not guess from the working directory, assume an adapter-specific
install location, or substitute a different copy of the skill.
