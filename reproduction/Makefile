PYTHON ?= python
TYPST ?= typst
OUT ?= output/reproduction

FIGURES := $(notdir $(wildcard reproduction/typst/tcad-figure-*.typ))
PDFS := $(addprefix $(OUT)/,$(FIGURES:.typ=.pdf))

.PHONY: verify figures scaling dynamics
verify:
	$(PYTHON) reproduction/verify_archive.py --out $(OUT)/summary.json

figures: $(PDFS)
scaling: $(OUT)/tcad-figure-scaling.pdf
dynamics: $(OUT)/tcad-figure-schedule.pdf $(OUT)/tcad-figure-large-dyn.pdf

$(OUT)/%.pdf: reproduction/typst/%.typ $(wildcard reproduction/typst/*.typ) $(wildcard reproduction/data/*.json)
	@mkdir -p $(OUT)
	$(TYPST) compile --root reproduction $< $@
