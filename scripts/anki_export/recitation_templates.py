"""Anki template for cumulative listen-and-recite Quarter-Hizb exercises."""

CSS = """
.recitation-card {
  font-family: system-ui, sans-serif;
  background: #14161f;
  color: #e8eaf0;
  padding: 18px;
  border-radius: 10px;
  min-height: 220px;
}
.recitation-header, .recitation-progress, .recitation-help {
  direction: ltr;
  text-align: center;
}
.recitation-header { color: #8b90a0; font-size: 13px; }
.recitation-phase { text-align: center; font-size: 24px; font-weight: 700; margin: 18px 0 4px; }
.recitation-timer {
  direction: ltr;
  text-align: center;
  font-size: 34px;
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  color: #8b90a0;
  margin: 4px 0;
}
.recitation-card.is-reciting .recitation-phase,
.recitation-card.is-reciting .recitation-timer { color: #4f8ef7; }
.recitation-progress { color: #8b90a0; font-size: 14px; margin-bottom: 18px; }
.recitation-resume {
  direction: ltr;
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 10px 0 16px;
  color: #8b90a0;
  font-size: 13px;
}
.recitation-resume select, .recitation-resume button {
  border: 1px solid #4b5268;
  border-radius: 6px;
  background: #202431;
  color: #e8eaf0;
  padding: 7px 10px;
  font: inherit;
}
.recitation-resume button { cursor: pointer; background: #265fa8; border-color: #3675c5; }
.recitation-resume button.is-active { background: #9b3d3d; border-color: #cf6262; }
.recitation-text {
  direction: rtl;
  text-align: justify;
  line-height: 2.6;
  font-family: 'Traditional Arabic', 'Scheherazade New', 'Amiri', serif;
  font-size: 26px;
}
.recitation-text.is-hidden { visibility: hidden; }
.mushaf-pages { display: flex; flex-direction: column; align-items: center; gap: 16px; }
.mushaf-page {
  box-sizing: border-box;
  width: 620px;
  max-width: 100%;
  padding: 18px 14px 12px;
  color: #211a12;
  background: #f8f0dc;
  border: 1px solid #bda978;
  border-radius: 4px;
  box-shadow: 0 3px 12px rgba(0,0,0,.28);
  overflow: hidden;
}
.mushaf-line {
  direction: rtl;
  display: flex;
  flex-flow: row nowrap;
  justify-content: center;
  align-items: baseline;
  width: 100%;
  height: 2em;
  white-space: nowrap;
}
.mushaf-word {
  display: inline-block;
  font-size: clamp(15px, 4.65vw, 29px);
  line-height: 1.85;
  transition: color .15s, opacity .15s, text-shadow .15s;
}
.mushaf-word.is-context { opacity: .28; }
.mushaf-word.is-future { opacity: .42; }
.mushaf-word.is-active { opacity: 1; color: #111; text-shadow: 0 0 1px rgba(17,17,17,.25); }
.recitation-card.is-reciting .mushaf-word.is-active { color: #075da8; }
.mushaf-page-number { direction: ltr; text-align: center; color: #806e45; font-size: 11px; margin-top: 5px; }
.ayah-marker {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 1px solid #6b7280;
  color: #6b7280;
  font-size: 11px;
  font-family: system-ui, sans-serif;
  margin: 0 4px;
  vertical-align: middle;
}
.recitation-help { color: #8b90a0; font-size: 12px; margin-top: 18px; }
hr.qh-sep { border: none; border-top: 1px solid #2e3140; margin: 16px 0; }
"""

FRONT_TEMPLATE = """
<div class="recitation-card">
  <div class="recitation-header">Quarter-Hizb {{QHId}} &middot; {{SurahLabel}}</div>
  {{#AudioTag}}<div class="recitation-audio">{{AudioTag}}</div>{{/AudioTag}}
  <div class="recitation-phase">Preparing…</div>
  <div class="recitation-timer">--:--</div>
  <div class="recitation-progress"></div>
  <div class="recitation-resume">
    <button type="button" class="recitation-previous">&#9664;</button>
    <label>Ayah <span class="recitation-scrub-label"></span>
      <input type="range" class="recitation-start" min="0" step="1" value="0">
    </label>
    <button type="button" class="recitation-next">&#9654;</button>
    <button type="button" class="recitation-start-button">Play this ayah</button>
    <button type="button" class="recitation-page-button">Play page through this ayah</button>
    <button type="button" class="recitation-repeat-ayah-button">Repeat this ayah</button>
    <button type="button" class="recitation-repeat-page-button">Repeat page through this ayah</button>
  </div>
  <div class="recitation-text is-hidden"></div>
  <div class="mushaf-pages"></div>
  <div class="recitation-help">Listen without visual prompting, then follow the revealed Mushaf passage during “Recite”.</div>
  <script type="application/json" class="recitation-data">{{WordsJson}}</script>
  <script type="application/json" class="recitation-mushaf">{{FullTextHtml}}</script>
  <script>
  (function () {
    var root = document.currentScript.closest('.recitation-card');
    var cardData = JSON.parse(root.querySelector('.recitation-data').textContent);
    var ayahs = cardData.ayahs;
    var timeline = cardData.timeline;
    var pages = JSON.parse(root.querySelector('.recitation-mushaf').textContent);
    var phaseEl = root.querySelector('.recitation-phase');
    var timerEl = root.querySelector('.recitation-timer');
    var progressEl = root.querySelector('.recitation-progress');
    var textEl = root.querySelector('.recitation-text');
    var pagesEl = root.querySelector('.mushaf-pages');
    var scrubber = root.querySelector('.recitation-start');
    var scrubLabel = root.querySelector('.recitation-scrub-label');
    var startButton = root.querySelector('.recitation-start-button');
    var pageButton = root.querySelector('.recitation-page-button');
    var repeatAyahButton = root.querySelector('.recitation-repeat-ayah-button');
    var repeatPageButton = root.querySelector('.recitation-repeat-page-button');
    var previousButton = root.querySelector('.recitation-previous');
    var nextButton = root.querySelector('.recitation-next');
    var audio = root.querySelector('audio');
    var currentIndex = 0;
    var phase = 'idle';
    var ayahPlaybackRequested = false;
    var playbackEndMs = 0;
    var playbackStartMs = 0;
    var repeatMode = null;
    var repeatRemaining = 0;
    var REPEAT_PASSES = 7;
    var pagePlaybackActive = false;
    var suppressPauseReveal = false;
    scrubber.max = Math.max(0, timeline.length - 1);

    function renderAyahs(start, end) {
      if (pages.length) return;
      textEl.textContent = '';
      ayahs.slice(start, end).forEach(function (ayah) {
        var words = document.createTextNode(ayah.text + ' ');
        var marker = document.createElement('span');
        marker.className = 'ayah-marker';
        marker.textContent = ayah.number;
        textEl.appendChild(words);
        textEl.appendChild(marker);
      });
    }

    function installFont(fontName) {
      var id = 'qcf-' + fontName;
      if (document.getElementById(id)) return;
      var sourceName = fontName === 'QCF4_QBSML' ? fontName + '.woff2' : fontName + '_W.woff2';
      var style = document.createElement('style');
      style.id = id;
      style.textContent = '@font-face{font-family:"' + fontName + '";src:url("_' +
        sourceName + '") format("woff2");font-display:block;}';
      document.head.appendChild(style);
    }

    function renderMushaf() {
      if (!pages.length) return;
      var fonts = {};
      pages.forEach(function (page) {
        fonts[page.font] = true;
        page.lines.forEach(function (line) {
          line.forEach(function (word) { fonts[word.f] = true; });
        });
      });
      Object.keys(fonts).forEach(installFont);
      pages.forEach(function (page) {
        var pageEl = document.createElement('div');
        pageEl.className = 'mushaf-page';
        pageEl.dataset.page = page.page;
        page.lines.forEach(function (line) {
          var lineEl = document.createElement('div');
          lineEl.className = 'mushaf-line';
          line.forEach(function (word) {
            var wordEl = document.createElement('span');
            wordEl.className = 'mushaf-word';
            wordEl.dataset.verse = word.v;
            wordEl.textContent = word.c;
            wordEl.style.fontFamily = '"' + word.f + '"';
            lineEl.appendChild(wordEl);
          });
          pageEl.appendChild(lineEl);
        });
        var number = document.createElement('div');
        number.className = 'mushaf-page-number';
        number.textContent = page.page;
        pageEl.appendChild(number);
        pagesEl.appendChild(pageEl);
      });
      textEl.style.display = 'none';
    }

    function highlightMushaf(start, end, reciting, pageNumber) {
      if (!pages.length) return;
      var target = {};
      var active = {};
      ayahs.forEach(function (ayah, index) {
        var key = ayah.surah + ':' + ayah.number;
        target[key] = true;
        if (index >= start && index < end) active[key] = true;
      });
      // Keep the fixed page box in place even when every Quran glyph is hidden.
      pagesEl.style.visibility = 'visible';
      pagesEl.querySelectorAll('.mushaf-page').forEach(function (page) {
        page.style.display = parseInt(page.dataset.page, 10) === pageNumber ? 'block' : 'none';
      });
      pagesEl.querySelectorAll('.mushaf-word').forEach(function (word) {
        var key = word.dataset.verse;
        var inTarget = !!target[key];
        var isActive = inTarget && !!active[key];
        word.className = 'mushaf-word ' +
          (!inTarget ? 'is-context' : (isActive ? 'is-active' : 'is-future'));
        // Inline styles are intentional: some Anki mobile WebViews have been
        // inconsistent about applying dynamically-added class rules to QCF fonts.
        word.style.opacity = isActive ? '1' : '0';
        word.style.color = isActive ? (reciting ? '#075da8' : '#211a12') : '#756d60';
        word.style.backgroundColor = isActive && reciting ? 'rgba(79,142,247,.13)' : 'transparent';
      });
    }

    function formatTimer(milliseconds) {
      var remainingSeconds = Math.max(0, Math.ceil(milliseconds / 1000));
      var minutes = Math.floor(remainingSeconds / 60);
      var seconds = remainingSeconds % 60;
      return String(minutes).padStart(2, '0') + ':' +
        String(seconds).padStart(2, '0');
    }

    function updateRepeatButtons() {
      var ayahActive = repeatMode === 'ayah';
      var pageActive = repeatMode === 'page';
      repeatAyahButton.textContent = ayahActive ? 'Stop repeating ayah' : 'Repeat this ayah';
      repeatPageButton.textContent = pageActive
        ? 'Stop repeating page' : 'Repeat page through this ayah';
      repeatAyahButton.classList.toggle('is-active', ayahActive);
      repeatPageButton.classList.toggle('is-active', pageActive);
    }

    function cancelRepeat() {
      repeatMode = null;
      repeatRemaining = 0;
      updateRepeatButtons();
    }

    function pauseWithoutReveal() {
      if (!audio) return;
      suppressPauseReveal = true;
      audio.pause();
      window.setTimeout(function () { suppressPauseReveal = false; }, 100);
    }

    function revealPausedPassage() {
      var current = timeline[currentIndex];
      phaseEl.textContent = 'Paused';
      progressEl.textContent = 'Ayahs ' + ayahs[current.start].number + '–' +
        ayahs[current.through - 1].number + ' · page ' + current.page;
      renderAyahs(current.start, current.through);
      highlightMushaf(current.start, current.through, true, current.page);
      textEl.classList.remove('is-hidden');
    }

    function showReady(index) {
      cancelRepeat();
      currentIndex = Math.max(0, Math.min(timeline.length - 1, index));
      var current = timeline[currentIndex];
      scrubber.value = currentIndex;
      scrubLabel.textContent = ayahs[currentIndex].number + ' · page ' + current.page;
      phase = 'idle';
      pauseWithoutReveal();
      phaseEl.textContent = 'Ready';
      timerEl.textContent = '--:--';
      progressEl.textContent = 'Play ayah ' + ayahs[currentIndex].number +
        ', then recite ayahs ' + ayahs[current.start].number + '–' +
        ayahs[current.through - 1].number;
      root.classList.remove('is-reciting');
      renderAyahs(current.start, current.start);
      highlightMushaf(current.start, current.start, false, current.page);
      textEl.classList.add('is-hidden');
    }

    function showListening(current, pagePlayback) {
      pagePlaybackActive = pagePlayback;
      var first = pagePlayback ? timeline[current.start] : current;
      phase = 'listen';
      phaseEl.textContent = 'Listen';
      progressEl.textContent = pagePlayback
        ? 'Page ' + current.page + ' · ayahs ' + ayahs[current.start].number + '–' +
          ayahs[current.through - 1].number
        : 'New ayah ' + ayahs[currentIndex].number + ' · page ' + current.page;
      playbackEndMs = current.audio_end_ms;
      timerEl.textContent = formatTimer(playbackEndMs - first.audio_start_ms);
      renderAyahs(current.start, current.start);
      highlightMushaf(current.start, current.start, false, current.page);
      textEl.classList.add('is-hidden');
      playbackStartMs = first.audio_start_ms;
      return playbackStartMs;
    }

    function playControlledAudio() {
      if (!audio) return;
      audio.currentTime = playbackStartMs / 1000;
      ayahPlaybackRequested = true;
      var result = audio.play();
      if (result && result.catch) {
        result.catch(function () {
          ayahPlaybackRequested = false;
          cancelRepeat();
        });
      }
    }

    function startRound(index, pagePlayback) {
      var interruptedFullPlayback = phase === 'full' || phase === 'full-paused';
      showReady(index);
      var current = timeline[currentIndex];
      showListening(current, pagePlayback);
      if (interruptedFullPlayback && !pagePlayback) phase = 'replay-from-full';
      playControlledAudio();
    }

    function toggleRepeat(index, pagePlayback) {
      var requestedMode = pagePlayback ? 'page' : 'ayah';
      if (repeatMode === requestedMode) {
        showReady(currentIndex);
        return;
      }
      showReady(index);
      repeatMode = requestedMode;
      repeatRemaining = REPEAT_PASSES;
      updateRepeatButtons();
      var current = timeline[currentIndex];
      showListening(current, pagePlayback);
      progressEl.textContent = pagePlayback ? 'Repeating page passage' : 'Repeating selected ayah';
      playControlledAudio();
    }

    function finishListening() {
      pauseWithoutReveal();
      if (phase === 'replay-from-full') {
        if (currentIndex + 1 < timeline.length) {
          currentIndex += 1;
          var next = timeline[currentIndex];
          audio.currentTime = next.audio_start_ms / 1000;
          scrubber.value = currentIndex;
          scrubLabel.textContent = ayahs[currentIndex].number + ' · page ' + next.page;
          phase = 'full-paused';
          phaseEl.textContent = 'Paused';
          timerEl.textContent = '--:--';
          progressEl.textContent = 'Press the audio player to continue full playback';
          renderAyahs(next.start, next.start);
          highlightMushaf(next.start, next.start, false, next.page);
          textEl.classList.add('is-hidden');
        } else {
          phase = 'complete';
          phaseEl.textContent = 'Complete';
          progressEl.textContent = 'Full Quarter-Hizb completed';
        }
        return;
      }
      if (repeatMode && repeatRemaining > 1) {
        repeatRemaining -= 1;
        timerEl.textContent = formatTimer(playbackEndMs - playbackStartMs);
        playControlledAudio();
        return;
      }
      cancelRepeat();
      beginRecitation();
    }

    if (audio) {
      audio.addEventListener('pause', function () {
        if (!suppressPauseReveal &&
            (phase === 'full' || phase === 'listen' || phase === 'replay-from-full')) {
          revealPausedPassage();
        }
      });
      audio.addEventListener('play', function () {
        if (ayahPlaybackRequested) {
          ayahPlaybackRequested = false;
        } else if (phase === 'full-paused') {
          phase = 'full';
          phaseEl.textContent = 'Full Quarter-Hizb';
          timerEl.textContent = '--:--';
          progressEl.textContent = 'Playing uninterrupted';
          var resumed = timeline[currentIndex];
          renderAyahs(resumed.start, resumed.start);
          highlightMushaf(resumed.start, resumed.start, false, resumed.page);
          textEl.classList.add('is-hidden');
        } else if (phase === 'full') {
          phaseEl.textContent = 'Full Quarter-Hizb';
          progressEl.textContent = 'Playing uninterrupted';
          var fullCurrent = timeline[currentIndex];
          renderAyahs(fullCurrent.start, fullCurrent.start);
          highlightMushaf(fullCurrent.start, fullCurrent.start, false, fullCurrent.page);
          textEl.classList.add('is-hidden');
        } else if (phase === 'listen' || phase === 'replay-from-full') {
          showListening(timeline[currentIndex], pagePlaybackActive);
        } else if (phase !== 'full') {
          cancelRepeat();
          phase = 'full';
          audio.currentTime = 0;
          phaseEl.textContent = 'Full Quarter-Hizb';
          timerEl.textContent = '--:--';
          progressEl.textContent = 'Playing uninterrupted';
          root.classList.remove('is-reciting');
          textEl.classList.add('is-hidden');
        }
      });
      audio.addEventListener('ended', function () {
        if (phase === 'listen' || phase === 'replay-from-full') {
          finishListening();
        } else if (phase === 'full') {
          phase = 'idle';
          phaseEl.textContent = 'Complete';
          progressEl.textContent = 'Full Quarter-Hizb completed';
        }
      });
    }

    function beginRecitation() {
      var current = timeline[currentIndex];
      phase = 'recite';
      phaseEl.textContent = 'Recite';
      timerEl.textContent = 'No time limit';
      root.classList.add('is-reciting');
      renderAyahs(current.start, current.through);
      highlightMushaf(current.start, current.through, true, current.page);
      textEl.classList.remove('is-hidden');
    }

    function update() {
      var current = timeline[currentIndex];
      if (phase === 'full' && audio) {
        var fullTimeMs = audio.currentTime * 1000;
        for (var index = 0; index < timeline.length; index++) {
          if (fullTimeMs >= timeline[index].audio_start_ms &&
              fullTimeMs < timeline[index].audio_end_ms) {
            if (index !== currentIndex) {
              currentIndex = index;
              current = timeline[currentIndex];
              scrubber.value = currentIndex;
              scrubLabel.textContent = ayahs[currentIndex].number + ' · page ' + current.page;
              renderAyahs(current.start, current.start);
              highlightMushaf(current.start, current.start, false, current.page);
            }
            break;
          }
        }
      } else if ((phase === 'listen' || phase === 'replay-from-full') && audio) {
        var remaining = playbackEndMs - (audio.currentTime * 1000);
        timerEl.textContent = formatTimer(remaining);
        if (remaining <= 40) {
          finishListening();
        }
      }
      window.setTimeout(update, 100);
    }

    scrubber.addEventListener('input', function () { showReady(parseInt(scrubber.value, 10)); });
    startButton.addEventListener('click', function () { startRound(parseInt(scrubber.value, 10), false); });
    pageButton.addEventListener('click', function () { startRound(parseInt(scrubber.value, 10), true); });
    repeatAyahButton.addEventListener('click', function () {
      toggleRepeat(parseInt(scrubber.value, 10), false);
    });
    repeatPageButton.addEventListener('click', function () {
      toggleRepeat(parseInt(scrubber.value, 10), true);
    });
    previousButton.addEventListener('click', function () { showReady(currentIndex - 1); });
    nextButton.addEventListener('click', function () { showReady(currentIndex + 1); });
    renderMushaf();
    updateRepeatButtons();
    showReady(0);
    update();
  })();
  </script>
</div>
"""

BACK_TEMPLATE = """
{{FrontSide}}
"""
