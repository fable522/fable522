PY ?= python3
OUT ?= out

.PHONY: video picture score preview clean

video: $(OUT)/fable-5.2.mp4

picture $(OUT)/master.mp4: render.mjs $(wildcard film/*.js) film/index.html
	node render.mjs --out=$(OUT)/master.mp4 --crf=18 --preset=medium

score $(OUT)/score.wav: audio/score.py
	mkdir -p $(OUT)
	$(PY) audio/score.py $(OUT)/score.wav

$(OUT)/fable-5.2.mp4: $(OUT)/master.mp4 $(OUT)/score.wav
	ffmpeg -hide_banner -loglevel error -y -i $(OUT)/master.mp4 -i $(OUT)/score.wav \
		-map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart $@

# contact sheet of 24 frames across the film
preview:
	node render.mjs --times=3,6.4,8.5,11,14,17,19.5,22.5,25,27.5,30,32.5,35.5,38,40.5,43,45.5,49.8,53,55.5,56.6,59.5,62.5,68 \
		--sheet=4x6 --out=$(OUT)/preview.jpg

clean:
	rm -rf $(OUT)
