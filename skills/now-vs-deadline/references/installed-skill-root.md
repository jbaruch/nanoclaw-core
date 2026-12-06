# Installed Skill Root

Use the directory Claude resolves for this loaded skill via
`${CLAUDE_SKILL_DIR}`, whether Tessl or ACR installed it. This is a
Claude skill substitution, not a shell environment variable. The
command steps address only co-shipped files under that directory.
If the skill was read as raw Markdown, load it through the Skill
tool before running its commands. Do not guess a directory from the
shell working directory or substitute another skill’s files.
