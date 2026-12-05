## ADDED Requirements

### Requirement: Palette tokenization is deterministic
All SVG word-cloud entry points SHALL use the same tokenization default and
SHALL support continuous, coarse, and strong color cardinality policies.

#### Scenario: Shared default
- **WHEN** a caller omits palette tokenization
- **THEN** the resolver, renderer, and generator SHALL all use `coarse`

#### Scenario: Strong tokenization
- **WHEN** forty words use `strong` tokenization
- **THEN** the renderer SHALL emit no more than four palette colors

### Requirement: Per-call style overrides are strict and isolated
The object-oriented generator SHALL validate each override against the strict
runtime settings model and SHALL NOT mutate its base settings.

#### Scenario: Topic and language outputs
- **WHEN** one generator emits topic and language SVGs with separate palettes
- **THEN** each root SHALL have its matching semantic ID and the base settings
  SHALL remain unchanged

#### Scenario: Unknown override
- **WHEN** a caller supplies an unknown setting or malformed color
- **THEN** generation SHALL fail before writing output

### Requirement: Renderer boundaries fail closed
SVG-only style controls SHALL NOT be silently accepted by the classic PNG
renderer.

#### Scenario: Classic style override
- **WHEN** classic generation receives a style variant, explicit palette,
  custom color function, or non-default tokenization
- **THEN** generation SHALL fail with an SVG-renderer requirement

### Requirement: Output routing remains explicit
Markdown fallback SHALL preserve a caller's resolved output target and filename
overrides SHALL be bare filenames.

#### Scenario: Explicit markdown target
- **WHEN** frequencies are loaded from markdown for an explicit output path
- **THEN** the result SHALL be written only to that path

#### Scenario: Redirected aggregate profile generation
- **WHEN** the aggregate generator receives an output directory
- **THEN** the generated files SHALL follow their profile-relative paths under that directory, and sections and skills SHALL modify the copied README
- **AND** the topic and language word clouds SHALL use distinct output paths

### Requirement: All word-cloud renderers follow the advertised roster
The standalone module SHALL use the concrete renderer roster for its all-renderers selector.

#### Scenario: Select every renderer
- **WHEN** the caller selects `--renderer all`
- **THEN** each concrete renderer, including Fractal, SHALL generate one output for each selected source

#### Scenario: Use default renderer and sources
- **WHEN** the caller uses the default renderer and sources
- **THEN** the module SHALL write exactly the two typographic SVGs for topics and languages

### Requirement: Dense typographic placement preserves its layout
Spatial acceleration SHALL preserve placement order, coordinates, size, rotation,
color and weight for identical inputs. Candidate selection SHALL retain the exact
padded bounding-box intersection rule, including its treatment of touching edges.

#### Scenario: Dense public canvas
- **WHEN** the existing 322-term fixture is rendered on its 1600 by 520 canvas
- **THEN** all terms fit at the existing minimum font size without overlap and
  the original covered test completes within its existing timeout
