# Ergo TKL — reproducible build commands
# Usage:
#   make mockup     regenerate the 1:1 paper mockup
#   make kicad      regenerate KiCad boards, BOM and JLC files
#   make firmware   regenerate QMK/Vial files from keys_kicad.csv
#   make case       regenerate 3D-printed case and plates
#   make test       run the generation smoke test
#   make ci         same as test, intended for CI runners
#   make ci-case    regenerate the case and fail if the committed files differ
#                   (the weekly CI job runs this; CadQuery is too heavy for the main CI)

PYTHON  ?= python3
OUTDIR  ?= out

.PHONY: all mockup kicad firmware case test ci ci-case

all: mockup kicad firmware case

mockup:
	$(PYTHON) scripts/make_mockup.py $(OUTDIR)/ergo_tkl_v7_mockup_A4.pdf

kicad:
	$(PYTHON) scripts/gen_kicad.py --out $(OUTDIR)

firmware: kicad
	$(PYTHON) scripts/gen_qmk.py --csv $(OUTDIR)/keys_kicad.csv --out firmware/ergo_tkl

case: kicad
	$(PYTHON) scripts/gen_case.py \
		--pcb $(OUTDIR)/ergo_tkl_left.kicad_pcb $(OUTDIR)/ergo_tkl_right.kicad_pcb \
		--keys $(OUTDIR)/keys_kicad.csv \
		--out $(OUTDIR)/case

test: kicad firmware
	$(PYTHON) scripts/smoke_test.py \
		--csv $(OUTDIR)/keys_kicad.csv \
		--pcb $(OUTDIR)/ergo_tkl_left.kicad_pcb $(OUTDIR)/ergo_tkl_right.kicad_pcb \
		--bom $(OUTDIR)/bom.csv \
		--qmk firmware/ergo_tkl
	@echo "Smoke test passed"

ci: test

ci-case: case
	@if ! git diff --exit-code --stat -- $(OUTDIR)/case ':(exclude)*.png'; then \
		echo "Case files differ from the commit: run make case and commit the result" >&2; exit 1; \
	fi
