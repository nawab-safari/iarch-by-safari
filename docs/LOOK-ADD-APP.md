# Adding an app adapter to the Look Core

A manifest is an opt-in, reviewed adapter, not permission to rewrite an application's main
file. Keep the app's personal file intact: prefer a documented include or an app-owned
`conf.d` directory, and verify that include mechanism against the exact upstream version
before adding it. Never make a shell command from a template or manifest string.

## Contract

1. Create `data/templates/<id>/manifest.json` and a sibling `<name>.in`. The manifest has a
   home-relative `target`, sibling `template`, `required_tool`, and `format` (`managed-markers`
   or `dedicated-file`). Optional `validate` and `reload` are argv arrays. The only supported
   placeholder in an argv is `{target}`. `data/schemas/template-manifest.schema.json` rejects
   unknown keys.
2. Cite official documentation and the verified minimum version in the manifest's review
   record. If a command or setting is not verified, do not ship it as active; document it as
   `TODO(verify)` and make the app safely skip.
3. Templates have substitutions only: `{{ palette.accent }}` and its `.hex`/`.rgb` variants.
   No loops, includes, conditionals, shell expansion or executable expressions. Validate
   untrusted look values before rendering.
4. Add the manifest/document pair to `tests/test_data_files.py` and the matching literal in
   `.github/workflows/iarch-checks.yml`. Add fixture tests for missing tools, invalid template,
   validator rejection, reload failure, user-content preservation, drift, apply rollback and
   undo. Never make the test require a real user session.
5. Test in an isolated HOME: `iarch-look status --json`, `iarch-look apply --dry-run`, then apply
   one app and `iarch-look undo`. Compare target bytes before and after. The first live test
   must be on a disposable user profile with a backup of the target file.

The only current adapter is the fish `conf.d` fragment. Other app cards deliberately report
`not managed` or `not installed` until an individually verified adapter exists; the CLI does
not claim that a preset name alone themes an app.
