---
name: add-app
description: Add a Kubernetes application by gathering its deployment requirements, writing Flux and Helm manifests directly under kubernetes/apps, and validating the result.
---

# Add a New Application

This skill is the source of truth for the app-creation workflow and repository conventions below.
Ask about the app's needs, then write the required manifests directly.

Read `.agents/instructions/sorting_instructions.md` before writing manifests. Verify changing facts
such as chart versions, image tags, and supported chart values against the current repository and
upstream documentation. Existing apps are examples of specific integrations, not defaults to copy
wholesale.

## 1. Work out what the app needs

Start with the user's request and inspect the relevant existing namespace and integrations. Research
technical facts you can establish yourself; ask the user for missing intent and choices. Group
related questions, offer sensible options, and skip anything already answered. Ask follow-up
questions only when an answer introduces a new requirement.

Work through these decisions before writing the affected manifests:

- **Identity:** App name and namespace; reuse an existing namespace or create one.

- **Deployment:** Container with app-template or an upstream Helm chart; long-running service,
  background worker, or scheduled job. Research the image/chart and recommend the appropriate
  approach if the user has no preference.

- **Networking:** Whether a Service is needed, its ports/protocols, and whether a hostname is
  wanted. For a route, ask internal or public exposure and establish the hostname. Suggest internal
  exposure and `"{{ .Release.Name }}.idahobealefamily.com"`; do not expose an app publicly without
  the user's choice.

- **Data:** Whether state must survive restarts, the data paths and capacity, and whether it needs
  kopiur backup, an existing claim, NFS, or only ephemeral storage. Do not equate all persistence
  with backup.

- **Configuration:** Required environment variables, mounted files, Secret names/keys, and external
  services. Ask for missing configuration choices rather than guessing them.

- **Operation:** Dependencies on other Flux Kustomizations, required schedule/timezone, and any
  user-specified resource or placement constraints.

Verify the image's listening port, supported UID/GID, writable paths, and health checks from
upstream documentation. Do not ask the user to supply facts you can verify. Summarize the selected
deployment shape before writing files; proceed when the needed choices are established without
adding a separate approval gate.

Never request secret values in chat or create/edit secrets or ignored files under the repository's
agent rules. Reference user-managed Secrets and report any provisioning prerequisite. Do not
silently leave an unresolved choice as a placeholder in a deployment manifest.

Useful examples to inspect when relevant:

| Reference app                          | Shows                                                                      |
| -------------------------------------- | -------------------------------------------------------------------------- |
| `kubernetes/apps/network/echo-server`  | Minimal stateless app + route                                              |
| `kubernetes/apps/media/recyclarr`      | Secrets, config file via configMapGenerator, kopiur-backed persistence     |
| `kubernetes/apps/selfhosted/searxng`   | Custom probes, CiliumNetworkPolicy, valkey dependency                      |
| `kubernetes/apps/selfhosted/it-tools/` | a long-running service with a route, network policy, and configMap mounts. |

Inspect only the non-secret manifests needed for the task.

## 2. Prepare the app branch

Once the app name is established, use `create-app/<app>` as the working branch before writing
manifests. This naming convention overrides the default branch prefix for this workflow.

Inspect the working tree and query `origin` for the branch before creating anything. If the branch
exists locally, switch to it; if it exists only on `origin`, create a local branch tracking it.
If neither exists, create the local branch from the current HEAD. Preserve unrelated work and do
not reset, overwrite, or force-push an existing branch. If switching would overwrite local changes
or the branch is checked out in another worktree, stop and report the conflict.

If the remote branch is missing, publish only this branch with
`git push --set-upstream origin create-app/<app>`, without creating a commit. If it already exists,
set the local branch's upstream to it without pushing local commits. Verify the local branch,
remote branch, and upstream. If the remote cannot be queried or publication fails, report the
blocker rather than treating the branch as absent or claiming setup succeeded.

Creating the missing remote branch is part of this workflow; committing app changes and pushing
subsequent commits still require an explicit request.

## 3. Write the app manifests

Inspect an existing destination before editing it. Create this layout directly, adding files only
when the selected deployment needs them:

```text
kubernetes/apps/<namespace>/<app>/
├── ks.yaml
└── app/
    ├── kustomization.yaml
    ├── helmrelease.yaml
    ├── externalsecret.yaml     # only if secrets are used and not using app-template
    └── resources/              # complex configuration files or additional manifests
```

Include the appropriate YAML language-server schema comments, following current files of the same
resource type. If there is a schema available in the `https://k8s-schemas.home-operations.com`
endpoint use that over any other schema.

### Flux Kustomization: ks.yaml

```yaml
---
# yaml-language-server: $schema=https://k8s-schemas.home-operations.com/kustomize.toolkit.fluxcd.io/kustomization_v1.json
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: <app>
spec:
  interval: 1h
  path: ./kubernetes/apps/<namespace>/<app>/app
  prune: true
  sourceRef:
    kind: ExternalArtifact
    name: <app>
  targetNamespace: <namespace>
```

Leave `wait`, `commonMetadata`, and `timeout` unset for an ordinary leaf app. Add actual
dependencies to `spec.dependsOn`. If another Kustomization depends on this app, establish readiness
with targeted `healthChecks` or `healthCheckExprs`, or use `wait: true` when no targeted checks are
defined. Do not combine `wait: true` with targeted checks. Merely depending on another app does not
require `wait: true` here. If the app has an NFS persistent volume add `spec.components: [../../../../components/zeroscaler]`

#### Kopiur-backed storage

For kopiur-backed storage, add `spec.components: [../../../../components/kopiur/statefulset]` and
`spec.postBuild.substitute.APP` set to the app name. Read the component for current substitutions
before adding overrides:

For another storage design, create or reference the agreed storage without adding the kopiur
component automatically. Add `postBuild.substituteFrom` only for ConfigMaps or Secrets whose
variables the manifests use. Omit unused `components` and `postBuild` blocks.

#### Postgresql

Verify which version of CNPG is needed based on what is available here `kubernetes/apps/database/cloudnative-pg/catalog/clusterimagecatalog.yaml`

Include the following prior to the app deployment Kustomization:

```yaml
---
# yaml-language-server: $schema=https://k8s-schemas.home-operations.com/kustomize.toolkit.fluxcd.io/kustomization_v1.json
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: <app>-database
spec:
  components:
    - ../../../../components/cnpg
    - ../../../../components/cnpg/initdb
    - ../../../../components/cnpg/vchord # If vchord extention is used.
  dependsOn:
    - name: cloudnative-pg-catalog
      namespace: database
    - name: cloudnative-pg-plugin
      namespace: database
  healthChecks:
    - apiVersion: postgresql.cnpg.io/v1
      kind: Cluster
      name: <app>-postgres
      namespace: <namespace>
    - apiVersion: postgresql.cnpg.io/v1
      kind: Database
      name: <app>
      namespace: <namespace>
  healthCheckExprs:
    - apiVersion: postgresql.cnpg.io/v1
      kind: Cluster
      current: status.conditions.exists(e, e.type == 'Ready' && e.status == 'True')
    - apiVersion: postgresql.cnpg.io/v1
      kind: Database
      current: has(status.applied) && status.applied
  interval: 1h
  path: ./kubernetes/apps/<namespace>/<app>/database
  postBuild:
    substitute:
      APP: <app>
      CNPG_MAJOR: "<major-version>"
  prune: true
  sourceRef:
    kind: ExternalArtifact
    name: <app>
  targetNamespace: <namespace>
```

### App Kustomization: app/kustomization.yaml

Use `kustomize.config.k8s.io/v1beta1`, kind `Kustomization`. Register `./helmrelease.yaml`,
and any additional resources actually created or already present. Do not
reference files that do not exist.

```yaml
---
# yaml-language-server: $schema=https://json.schemastore.org/kustomization
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ./externalsecret.yaml # only if secrets and not App-Template
  - ./helmrelease.yaml
```

If the app mounts config files, put them in `resources/` and append:

```yaml
configMapGenerator:
  - name: <app>-configmap
    files:
      - config.yaml=./resources/config.yaml
generatorOptions:
  disableNameSuffixHash: true
  annotations:
    kustomize.toolkit.fluxcd.io/substitute: disabled
```

### HelmRelease: app/helmrelease.yaml

Use `helm.toolkit.fluxcd.io/v2`, kind `HelmRelease`, with the app name as `metadata.name`.
Utilize the inline OCI repository like this:

```yaml
---
# yaml-language-server: $schema=https://k8s-schemas.home-operations.com/helm.toolkit.fluxcd.io/helmrelease_v2.json
apiVersion: helm.toolkit.fluxcd.io/v2
kind: HelmRelease
metadata:
  name: <app>
spec:
  chart:
    kind: OCIRepository
    spec:
      url: oci://<chart repository>
      ref:
        tag: <version>
  interval: 1h
  values:
    # chart specific values
```

App-template wraps the bjw-s Common Library. Its supported keys, including `controllers`,
`configMaps`, `externalSecrets`, `networkPolicies` and `persistence`, go directly under
`spec.values`, without an extra `common` or `app-template` level. Verify the selected chart
version's schema and values against the upstream references:

- [App-template and Common Library](https://bjw-s-labs.github.io/helm-charts/docs/app-template/reference/)
- [ConfigMaps](https://bjw-s-labs.github.io/helm-charts/docs/app-template/reference/configmaps/)
- [ExternalSecrets](https://bjw-s-labs.github.io/helm-charts/docs/app-template/reference/externalsecrets/)
- [NetworkPolicies](https://bjw-s-labs.github.io/helm-charts/docs/app-template/reference/networkpolicies/)

For app-template, construct `spec.values` from the selected requirements:

- Use an app-named controller and an `app` container. Set the controller type and schedule as
  required by the workload. Add `reloader.stakater.com/auto: "true"` to controller annotations for
  Secret/config reloads.
- Set `containers.app.image.repository` and a verified `tag`. Plain tags are acceptable;
  Renovate manages digest pinning and updates. Add only environment variables the image supports; do
  not assume it recognizes `PORT` or needs `TZ`.
- Set `defaultPodOptions.securityContext` for the image's verified UID/GID, with non-root execution
  where supported. Set `fsGroup` and `fsGroupChangePolicy: OnRootMismatch` when needed for volume
  ownership. Do not impose a universal UID/GID.
- Prefer container `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, and
  `readOnlyRootFilesystem: true` where supported. Add emptyDir mounts for required writable paths
  such as `/tmp`; do not add writable paths or privileges without an app requirement.
- Choose probes the workload supports. There is no universal `/ping` endpoint. A worker or scheduled
  job may not need a network probe. Set resource requests/limits appropriate to documented
  requirements or a comparable workload; identify initial sizing assumptions.
- When an HTTP route is requested, use `route.app.hostnames` and `route.app.parentRefs` with the
  selected `envoy-internal` or `envoy-external` gateway in namespace `networking`. Keep
  route/service references aligned and verify the rendered backend. Omit routes otherwise.

For an upstream chart, use its documented values and source configuration. Do not apply app-template
values or sorting overrides to a different chart. Explicitly wire any separately provisioned PVC
into that chart's supported persistence settings.

### Mounted configuration and Secrets

Choose placement according to the chart and configuration complexity:

- **App-template with basic configuration:** Define ConfigMaps in `spec.values.configMaps`, with
  file contents under the entry's `data`. Mount them through supported `persistence` values.

- **App-template requiring external secrets:** Define ExternalSecrets in
  `spec.values.externalSecrets`. Use an established secret store and confirmed remote keys;
  reference the resulting Secret from the workload.

- **App-template requiring network policies:** Define NetworkPolicies in
  `spec.values.networkPolicies`. The policy is defined to the app-name controller. The
  `spec.values.networkPolicies.app.type` will always be `cilium`. Ensure the policies align with the
  app's actual network requirements and the cluster's network configuration.

- **App-template with a complex configuration set spanning multiple files, such as Homepage:** Keep
  the configuration files in `app/resources/` and generate ConfigMaps with `configMapGenerator` in
  `app/kustomization.yaml`. Keep other basic ConfigMaps and ExternalSecrets in chart values.

- **An official or other upstream chart:** Follow that chart's documented values for configuration,
  secrets, mounts, and persistence. Put additional Kubernetes manifests the chart does not provide
  in `app/resources/`, including ExternalSecrets and ConfigMaps, and register them in
  `app/kustomization.yaml`. Keep external configuration files there too.

For file-backed ConfigMaps, use `generatorOptions.disableNameSuffixHash: true` for stable
HelmRelease references. Add
`generatorOptions.annotations.kustomize.toolkit.fluxcd.io/substitute: disabled` when the generated
configuration must bypass Flux substitution. Add matching configMap mounts, including `subPath` for
individual files. Files passed to `configMapGenerator.files` are configuration data; do not also
register them as Kubernetes resources. Register standalone manifests as
`./resources/<filename>.yaml`, or reference a resources-directory kustomization if present.

Do not assume Helm can read files from the surrounding Git checkout. Files in `app/resources/` are
not packaged into the OCI chart; use Kustomize generators for those files rather than chart
filesystem helpers.

ExternalSecret definitions contain references and metadata, not credential values. Create these
definitions when the required store and remote keys are established; do not invent a backend or
credentials. Ask for missing reference details without requesting secret values. Reference existing
user-managed Secrets by exact name and keys through `envFrom`, `env.valueFrom.secretKeyRef`, or the
upstream chart's documented equivalent. Register an existing app-local encrypted manifest when
needed without modifying its contents.

## 4. Register the app and namespace

For a new namespace, write `namespace.yaml` with `apiVersion: v1`, kind `Namespace`, literal
`metadata.name: _`, and annotation `kustomize.toolkit.fluxcd.io/prune: disabled`.

Write its `kustomization.yaml` with `apiVersion: kustomize.config.k8s.io/v1beta1`, kind
`Kustomization`, `namespace` set to the selected name, component `../../components/alerts`, and
resource `./namespace.yaml`.

Register `./<app>/ks.yaml` once in the namespace kustomization's resources, in Assending Order
with directory's first followed by the individual files. Preserve unrelated entries. Check
current namespace discovery under `kubernetes/flux/cluster/` before registering a namespace
elsewhere; do not invent a root kustomization when the current setup uses directory discovery.

Apply the repository's sorting conventions to authored manifests. Do not sort arbitrary
configuration embedded inside strings.

## 5. Validate and report

Run these checks with the selected app and namespace:

```fish
kustomize build "kubernetes/apps/$namespace/$app/app"
yamllint --config-file .github/linters/.yamllint.yaml "kubernetes/apps/$namespace/$app"
```

Validate changed namespace manifests too. A plain app-directory build does not expand Flux
`spec.components`, apply Flux substitutions, or render the Helm chart. For component integration,
use a temporary workspace and an offline Flux build to verify substitutions and generated resources.
Render the selected Helm chart with the authored values to check its schema and workload wiring,
including generated ConfigMaps and ExternalSecrets, their names and workload references, Service
selectors, route backends, and PVC names where applicable. For file-backed configuration, also
inspect the Kustomize-generated ConfigMap keys and mount paths; Helm rendering alone does not
include those resources. Avoid printing secret contents during validation.

Check that there are no placeholders, empty image/chart fields, invalid ports, or references to
missing local resources. Intentional Flux `${...}` substitutions and chart-supported Helm
expressions may remain literal before their respective rendering stages.

Report created files, selected deployment choices, validation results, and provisioning
prerequisites. Include the branch name and whether its remote branch was created or reused.
Distinguish local validation from runtime testing. Beyond publishing the missing app branch in
step 2, do not commit, push, open a PR, or apply resources to the cluster unless explicitly requested.
