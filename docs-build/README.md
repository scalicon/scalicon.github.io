# Documentation build

`theme/` contains the shared Zensical settings and templates.
`organizations/` contains each organization's styling and branding.

Run **Build and publish documentation** in GitHub Actions with the source repository,
Git tag, site title, organization profile, and `publish_path`. For private repositories,
configure the read-only `DOCS_SOURCE_TOKEN` secret with access to the source
repository (Contents and Metadata). Set the Pages source to **GitHub Actions**
before the first run, and run the workflow from the default branch.

The workflow uploads a downloadable build artifact and deploys the full Pages
snapshot. The `gh-pages` branch preserves earlier builds between runs.
The documentation entry point is `/<publish_path>/`, which redirects to
`latest/`, a full copy of the current tag. For example, use `openai-erlang/sdk` or
`openai-erlang/agents`. Enter the path without a leading or trailing slash. Leave `promote_latest` enabled for a new release;
disable it to publish an older tag without changing the current version.
Each documentation site has an independent version list. Different repositories
cannot publish to the same path.

The tag and GitHub counters are generated during the build.
An API failure leaves the counters hidden.

The local Docker preview uses the same generator in offline mode and supplies
its own navigation and demo version list.

Use `navigation/<owner>/<repository>.toml` to customize the menu with a
`nav` list. Other repositories use Zensical's automatic navigation. An
explicit `--navigation` takes precedence.
