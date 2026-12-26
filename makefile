.PHONY: all cad cadquery clean gcode code pcb-review mainboard ledboard pcb-v2

all: cad pcb code

cad: cadquery build/pcb/main/pcb.step build/pcb/ledboard/ledboard.step
pcb: mainboard ledboard pcb-v2
code: build/code/oasis build/code/firmware build/code/firmware-v2 build/code/firmware-v2-oneboard build/code/demoserver

cadquery: build/cadquery/top.step build/cadquery/bottom.step build/cadquery/underplate.step build/cadquery/top_plug.step build/cadquery/mister_mount_cover.step build/cadquery/sensor_basket.step build/cadquery/oasis.glb
gcode: build/cadquery/top.gcode build/cadquery/bottom.gcode build/cadquery/underplate.gcode build/cadquery/top_plug.gcode build/cadquery/sensor_basket.gcode
mainboard: build/pcb/main/schematic.pdf build/pcb/main/pcb.pdf build/pcb/main/pcb.step build/pcb/main/drc_results.txt build/pcb/main/gerbers.zip build/pcb/main/bom.csv build/pcb/main/pos.csv build/pcb/main/pcb_back.svg build/pcb/main/pcb_front.svg build/pcb/main/pcb_in1.svg build/pcb/main/pcb_in2.svg build/pcb/main/pcb_frontback.svg build/pcb/main/pcb_front3d.png build/pcb/main/pcb_back3d.png
ledboard: build/pcb/ledboard/schematic.pdf build/pcb/ledboard/ledboard.pdf build/pcb/ledboard/ledboard.step build/pcb/ledboard/drc_results.txt build/pcb/ledboard/gerbers.zip build/pcb/ledboard/bom.csv build/pcb/ledboard/pos.csv build/pcb/ledboard/ledboard_front.svg build/pcb/ledboard/ledboard_frontback.svg build/pcb/ledboard/ledboard_front3d.png

clean:
	rm -r build || true
	cd code/client && cargo clean || true
	cd code/demoserver && cargo clean || true
	cd code/esp32 && cargo clean || true
	cd code/terralib && cargo clean || true
	rm -r pcb/main/production || true
	rm -r pcb/ledboard/production || true


# CadQuery
################################################################################

CAD_SRC = oasis_constants.py $(wildcard cadquery/*.py cadquery/*/*.py)

# see PRINTED_PARTS in cadquery/oasis.py for the available names
build/cadquery/%.step: $(CAD_SRC)
	@mkdir -p $(@D)
	cq-cli --infile cadquery/oasis.py --expression="PRINTED_PARTS['$*']()" --outfile $@

build/cadquery/oasis.glb: $(CAD_SRC) build/pcb/main/pcb.step build/pcb/ledboard/ledboard.step
	@mkdir -p $(@D)
	cq-cli --infile cadquery/oasis.py --expression="terrarium(explode=0, vent_holes=True)" --outfile $@


# GCode for 3d printing
# NOTE: I don't actually use these gcode files directly - I use a gui slicer
# (PrusaSlicer), but these are useful for getting estimates on filament usage,
# print times, etc.
################################################################################

SLICER_FLAGS = --export-gcode --filament-type PLA --brim-type outer_only

build/cadquery/%.gcode: build/cadquery/%.step
	prusa-slicer $(SLICER_FLAGS) $^ --output $@


.PHONY: printtime
printtime: build/cadquery/bottom.gcode build/cadquery/top.gcode build/cadquery/underplate.gcode build/cadquery/top_plug.gcode build/cadquery/mister_mount_cover.gcode build/cadquery/sensor_basket.gcode
	grep "estimated printing time (normal" $^


# KiCad main board
################################################################################

build/pcb/main/schematic.pdf: pcb/main/pcb.kicad_sch
	@mkdir -p $(@D)
	kicad-cli sch export pdf --output $@ $^

build/pcb/main/pcb.pdf: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export pdf -l F.Cu,F.Mask,F.Silkscreen,F.Courtyard,Edge.Cuts,B.Cu,B.Mask,B.Silkscreen,B.Courtyard --output $@ $^

# TODO: include courtyard and mask?
# TODO: not happy with any of these svg outputs

build/pcb/main/pcb_front.svg: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l F.Mask,F.Silkscreen,F.Cu,F.Courtyard,Edge.Cuts --output $@ $^

build/pcb/main/pcb_in1.svg: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l In1.Cu,Edge.Cuts --output $@ $^

build/pcb/main/pcb_in2.svg: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l In2.Cu,Edge.Cuts --output $@ $^

build/pcb/main/pcb_back.svg: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	# TODO: --mirror
	kicad-cli pcb export svg --exclude-drawing-sheet -l B.Mask,B.Silkscreen,B.Cu,B.Courtyard,Edge.Cuts --output $@ $^

build/pcb/main/pcb_frontback.svg: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l B.Cu,B.Courtyard,B.Silkscreen,F.Cu,F.Courtyard,F.Silkscreen,Edge.Cuts --output $@ $^

PCB_RENDER_ARGS=--quality high --perspective --floor --preset=follow_pcb_editor

# Consider adding --include-tracks --include-zones
# It looks cooler with them, but it takes longer to process and results in a larger / more complicated output
# TODO: kicad 9.0.3 seems to have broken something with step export. The file still exports, but the process exits with exit code 2. I added the `|| true` as a temporary workaround, but this is a total hack and should be removed when possible.
build/pcb/main/pcb.step: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export step --subst-models --output $@ $^ || true

build/pcb/main/pcb.glb: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export glb --include-pads --include-silkscreen --include-soldermask --include-tracks --include-zones --subst-models -o $@ $^

build/pcb/main/pcb_front3d.png: pcb/main/pcb.kicad_pcb
	kicad-cli pcb render --side top --rotate ' -10,0,-90' $(PCB_RENDER_ARGS) --output $@ $^

build/pcb/main/pcb_back3d.png: pcb/main/pcb.kicad_pcb
	kicad-cli pcb render --side bottom --rotate ' -10,0,-90' $(PCB_RENDER_ARGS) --output $@ $^


build/pcb/main/gerbers.zip build/pcb/main/bom.csv build/pcb/main/pos.csv &: pcb/main/pcb.kicad_pcb
	mkdir -p build/pcb/main
	PYTHONPATH="pcb/Fabrication-Toolkit:${PYTHONPATH}" python3 -m plugins.cli --path $^ --autoTranslate --autoFill
	cp pcb/main/production/bom.csv build/pcb/main/bom.csv
	cp pcb/main/production/positions.csv build/pcb/main/pos.csv
	cp pcb/main/production/Terrarium_Control_Board*.zip build/pcb/main/gerbers.zip

# design rules check
build/pcb/main/drc_results.txt: pcb/main/pcb.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb drc --output $@ $^

.PHONY: main_drc
main_drc: build/pcb/main/drc_results.txt
	cat build/pcb/main/drc_results.txt


# KiCad LED board
################################################################################

build/pcb/ledboard/schematic.pdf: pcb/ledboard/ledboard.kicad_sch
	@mkdir -p $(@D)
	kicad-cli sch export pdf --output $@ $^

build/pcb/ledboard/ledboard.pdf: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli  pcb export pdf -l F.Cu,F.Mask,F.Silkscreen,F.Courtyard,Edge.Cuts,B.Cu,B.Mask,B.Silkscreen,B.Courtyard --output $@ $^

# TODO: include courtyard and mask?
# TODO: not happy with any of these svg outputs

build/pcb/ledboard/ledboard_front.svg: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l F.Silkscreen,F.Cu,F.Courtyard,Edge.Cuts --output $@ $^

build/pcb/ledboard/ledboard_frontback.svg: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export svg --exclude-drawing-sheet -l B.Cu,B.Courtyard,B.Silkscreen,F.Cu,F.Courtyard,F.Silkscreen,Edge.Cuts --output $@ $^

# Consider adding --include-tracks --include-zones
# It looks cooler with them, but it takes longer to process and results in a larger / more complicated output
build/pcb/ledboard/ledboard.step: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export step --subst-models --output $@ $^

build/pcb/ledboard/ledboard.glb: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb export glb --include-tracks --include-zones --subst-models -o $@ $^

build/pcb/ledboard/ledboard_front3d.png: pcb/ledboard/ledboard.kicad_pcb
	kicad-cli pcb render --zoom 0.9 --side top --rotate ' -10,0,-90' $(PCB_RENDER_ARGS) --output $@ $^


build/pcb/ledboard/gerbers.zip build/pcb/ledboard/bom.csv build/pcb/ledboard/pos.csv &: pcb/ledboard/ledboard.kicad_pcb
	mkdir -p build/pcb/ledboard
	PYTHONPATH="pcb/Fabrication-Toolkit:${PYTHONPATH}" python3 -m plugins.cli --path $^ --autoTranslate --autoFill
	cp pcb/ledboard/production/bom.csv build/pcb/ledboard/bom.csv
	cp pcb/ledboard/production/positions.csv build/pcb/ledboard/pos.csv
	cp pcb/ledboard/production/Terrarium_LED_Board*.zip build/pcb/ledboard/gerbers.zip

# design rules check
build/pcb/ledboard/drc_results.txt: pcb/ledboard/ledboard.kicad_pcb
	@mkdir -p $(@D)
	kicad-cli pcb drc --output $@ $^

.PHONY: drc_ledboard
drc_ledboard: build/pcb/ledboard/drc_results.txt
	cat build/pcb/ledboard/drc_results.txt


# Rust code
################################################################################

# These always run because cargo keeps track of what needs to be rebuilt.
.PHONY: build/code/firmware build/code/firmware-v2 build/code/firmware-v2-oneboard build/code/oasis build/code/demoserver

# code that runs on the esp32-c3 of version 1 boards
build/code/firmware:
	@mkdir -p $(@D)
	cd code/esp32 && cargo build --release --bin oasis
	cp code/esp32/target/riscv32imc-esp-espidf/release/oasis $@

# code that runs on the esp32-c6 of version 2 boards
V2_CARGO_ENV = MCU=esp32c6
V2_CARGO_FLAGS = --release --bin oasis --target riscv32imac-esp-espidf

build/code/firmware-v2:
	@mkdir -p $(@D)
	cd code/esp32 && $(V2_CARGO_ENV) cargo build $(V2_CARGO_FLAGS)
	cp code/esp32/target/riscv32imac-esp-espidf/release/oasis $@

# version 2 with everything on one board and a driver for each LED. This uses the same cargo target
# directory as firmware-v2, so they can't be built at the same time.
build/code/firmware-v2-oneboard: | build/code/firmware-v2
	@mkdir -p $(@D)
	cd code/esp32 && $(V2_CARGO_ENV) cargo build $(V2_CARGO_FLAGS) --features one-board
	cp code/esp32/target/riscv32imac-esp-espidf/release/oasis $@

build/code/binsize_info.txt: build/code/firmware
	@mkdir -p $(@D)
	cd code/esp32 && cargo espflash save-image --partition-table partitions.csv --chip esp32c3 --bin oasis /tmp/out.bin > /tmp/info.txt
	cp /tmp/info.txt $@

# build esp32 code, flash it to the mcu connected over usb, reboot it, watch its output.
.PHONY: deploy-to-esp32
deploy-to-esp32:
	cd code/esp32 && cargo run --release --bin oasis

.PHONY: deploy-to-esp32-v2
deploy-to-esp32-v2:
	cd code/esp32 && $(V2_CARGO_ENV) cargo run $(V2_CARGO_FLAGS)

.PHONY: deploy-to-esp32-v2-oneboard
deploy-to-esp32-v2-oneboard:
	cd code/esp32 && $(V2_CARGO_ENV) cargo run $(V2_CARGO_FLAGS) --features one-board

# command-line client
build/code/oasis:
	@mkdir -p $(@D)
	cd code/client && cargo build --release
	cp code/client/target/release/client $@

build/code/demoserver:
	@mkdir -p $(@D)
	cd code/demoserver && cargo build --release
	cp code/demoserver/target/release/demoserver $@

# note: esp32 directory is omitted below because `cargo test` would attempt to
# run the code on an actual esp32, not on the host computer. It still gets built,
# since it's part of the `code` target.
.PHONY: test-code
test-code: code
	cd code/client && cargo test
	cd code/demoserver && cargo test
	cd code/terralib && cargo test

.PHONY: cargo-clippy
cargo-clippy:
	cd code/client && cargo clippy
	cd code/demoserver && cargo clippy
	cd code/terralib && cargo clippy
	cd code/esp32 && cargo clippy

.PHONY: cargo-clippy-fix
cargo-clippy-fix:
	cd code/client && cargo clippy --fix --allow-dirty
	cd code/demoserver && cargo clippy --fix --allow-dirty
	cd code/terralib && cargo clippy --fix --allow-dirty
	cd code/esp32 && cargo clippy --fix --allow-dirty

# Other
################################################################################

# check for typos
# Install with `cargo install typos-cli`
.PHONY: typos
typos:
	typos README.md code/README.md pcb/README.md cadquery/* $(shell find code/**/src/ -name "*.rs") website/content/


.PHONY: update-website-photos
update-website-photos: pcb
	convert -density 600 build/pcb/ledboard/schematic.pdf website/content/docs/electronics/ledboard_schematic.png 
	convert -density 600 build/pcb/main/schematic.pdf website/content/docs/electronics/mainboard_schematic.png 
	cp build/pcb/main/pcb_front3d.png website/content/docs/electronics/mainboard_front3d.png
	cp build/pcb/main/pcb_back3d.png website/content/docs/electronics/mainboard_back3d.png
	cp build/pcb/ledboard/ledboard_front3d.png website/content/docs/electronics/ledboard_front3d.png

# Version 2 boards (KiCad 10)
################################################################################

PCB_V2_OUTPUTS=schematic.pdf erc.txt drc.txt board.step board.glb front3d.png back3d.png gerbers.zip
pcb-v2: $(foreach b,mainboard ledboard oneboard,$(addprefix build/pcb/v2/$(b)/,$(PCB_V2_OUTPUTS)))

define PCB_V2_RULES
build/pcb/v2/$(1)/%: BOARD=pcb/v2/$(1)/$(1).kicad_pcb
build/pcb/v2/$(1)/%: SCH=pcb/v2/$(1)/$(1).kicad_sch
$(addprefix build/pcb/v2/$(1)/,$(PCB_V2_OUTPUTS)): $(wildcard pcb/v2/$(1)/*.kicad_*) | build/pcb/v2/$(1)
build/pcb/v2/$(1):
	mkdir -p $$@
endef
$(foreach b,mainboard ledboard oneboard,$(eval $(call PCB_V2_RULES,$(b))))

build/pcb/v2/%/schematic.pdf:
	kicad-cli sch export pdf --output $@ $(SCH)
build/pcb/v2/%/erc.txt:
	kicad-cli sch erc --severity-error --exit-code-violations --output $@ $(SCH)
build/pcb/v2/%/drc.txt:
	kicad-cli pcb drc --severity-error --schematic-parity --exit-code-violations --output $@ $(BOARD)
build/pcb/v2/%/board.step:
	kicad-cli pcb export step --force --subst-models --output $@ $(BOARD)
build/pcb/v2/%/board.glb:
	kicad-cli pcb export glb --force --include-pads --include-silkscreen --include-soldermask --include-tracks --include-zones --subst-models --output $@ $(BOARD)
build/pcb/v2/%/front3d.png:
	kicad-cli pcb render --side top $(PCB_RENDER_ARGS) --output $@ $(BOARD)
build/pcb/v2/%/back3d.png:
	kicad-cli pcb render --side bottom $(PCB_RENDER_ARGS) --output $@ $(BOARD)
build/pcb/v2/%/gerbers.zip: pcb/v2/fab.py
	python3 pcb/v2/fab.py $(BOARD) $(dir $@)
