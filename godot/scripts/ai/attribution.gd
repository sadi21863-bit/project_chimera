extends RefCounted

## Attribution / licensing notices for the local-AI stack - the single source of truth.
##
## Two obligations have to reach the player:
##
##  1. The downloadable model. The default catalog entry is a community quant (GGUF) of Meta's
##     Llama-3.2-1B-Instruct, redistributed under the Llama 3.2 Community License. Every
##     catalog entry carries its own `source` and `license` (scripts/ai/model_catalog.gd), and
##     model_attribution() renders them into the one-line notice the settings screen shows.
##
##  2. The local inference runtime. NobodyWho (EUPL-1.2) is what actually runs the model (a
##     GDExtension with an embedded llama.cpp). EUPL-1.2 allows proprietary distribution of the
##     unmodified work, but requires that MODIFICATIONS be shared under the same licence.
##     Chimera ships the addon unmodified, so there is nothing to share - and the notice says so
##     explicitly instead of leaving the reader to work it out.
##
## Both strings live here so the settings screen - the only player-facing surface today, the
## project has no credits screen - and any future credits surface render exactly the same text.

const RUNTIME_NAME := "NobodyWho"
const RUNTIME_LICENSE := "EUPL-1.2"
const RUNTIME_URL := "https://nobodywho.ooo"


## One-line attribution for a model catalog entry: "<source> — License: <license>".
##
## The catalog entry is the authority (model_catalog.gd); this only formats it, so a new entry
## is attributed correctly without touching the settings screen.
static func model_attribution(entry: Dictionary) -> String:
	var source := str(entry.get("source", "")).strip_edges()
	var license := str(entry.get("license", "")).strip_edges()
	if source.is_empty() and license.is_empty():
		return "Model attribution — License: unknown"
	if source.is_empty():
		return "Model attribution — License: %s" % license
	if license.is_empty():
		return "%s — License: unknown" % source
	return "%s — License: %s" % [source, license]


## Paragraph attributing the local inference runtime and its share-alike obligation.
static func runtime_attribution() -> String:
	return ("Local inference runtime: %s (%s, %s). Chimera ships the addon unmodified; "
		+ "EUPL-1.2 requires that modifications to it be shared under the same licence, "
		+ "and there are none.") % [RUNTIME_NAME, RUNTIME_LICENSE, RUNTIME_URL]
