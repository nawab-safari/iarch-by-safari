# App templates

One subdirectory per optional, manifest-driven app adapter. A missing executable is a safe skip, never an install request. The manifest format is checked by `data/schemas/template-manifest.schema.json`; live config targets and reload hooks must be verified against the supported upstream app version before a template is enabled.
