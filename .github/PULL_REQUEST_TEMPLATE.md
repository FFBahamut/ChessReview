## Summary
Describe what this PR changes and why.

## Checklist
- [ ] Zero external runtime dependencies or CDN/network requests added
- [ ] No personal paths, real games, usernames, `config.json`, or `engines/` committed
- [ ] `python3 -m compileall -q .` passes
- [ ] `python3 -W error -m unittest discover -s tests -v` passes
- [ ] `bash -n run.sh scripts/setup_engine.sh` passes
- [ ] JS logic tests pass (`tests/test_ui_logic.js`)
