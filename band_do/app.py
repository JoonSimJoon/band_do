import sys
from copy import deepcopy
from pathlib import Path

from PySide6 import QtWidgets as W
from PySide6.QtCore import QSettings, QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor

from . import adtof, audio, guitar, project
from .drums import KIT, event
from .player import Player, gains, stretch
from .score import GRIDS
from .views import COLORS, NAMES, Sheet, Wave, clock

MODES = ("dsp", "umxl", "direct", "guitar")


def label(text, kind=""):
    w = W.QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(kind)
    return w


def button(text, fn=None, tip="", toggle=False):
    w = W.QPushButton(text)
    w.setAccessibleName(tip or text)
    w.setToolTip(tip or text)
    w.setCheckable(toggle)
    w.setAutoDefault(False)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    if fn:
        w.clicked.connect(lambda: fn())
    return w


def combo(items, fn=None):
    w = W.QComboBox()
    w.addItems(list(items))
    if fn:
        w.activated.connect(fn)
    return w


def box(*items, vertical=False, margin=0, spacing=7, kind=""):
    w = W.QFrame()
    w.setObjectName(kind)
    layout = (W.QVBoxLayout if vertical else W.QHBoxLayout)(w)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        elif isinstance(item, tuple):
            layout.addWidget(*item)
        else:
            layout.addWidget(item)
    return w


def col(*items, **kw):
    return box(*items, vertical=True, **kw)


class Job(QThread):
    progress = Signal(str, float)

    def __init__(self, task, done, *, allow_install=False):
        super().__init__()
        self.allow_install = allow_install
        self.task = task
        self.done = done
        self.error = None
        self.notice = ""

    def report(self, msg, pct):
        if self.isInterruptionRequested():
            raise InterruptedError()
        if msg.startswith(("가속 실패", "캐시 복구")):
            self.notice = msg
        self.progress.emit(msg, pct)

    def run(self):
        try:
            self.result = self.task(self.report)
        except Exception as e:
            self.error = e


class Window(W.QMainWindow):
    def __init__(self, home):
        super().__init__()
        self.home = Path(home)
        self.home.mkdir(exist_ok=True, parents=True)
        self.settings = QSettings(
            str(self.home / "settings.ini"), QSettings.Format.IniFormat
        )
        self.setWindowTitle("band_do")
        self.setStyleSheet(
            Path(__file__).with_name("theme.qss").read_text(encoding="utf-8")
        )
        self.player = Player()
        self.job = self.d = self.path = None
        self.zoom = 1
        self.bar = -1
        self.dirty = False
        self.selected = None
        self.past = []
        self.future = []
        self.resize(1360, 860)
        self.setMinimumSize(1080, 700)
        self.recovery = self.home / "recovery.banddo"
        self.autosave = QTimer(self, singleShot=True, interval=600)
        self.autosave.timeout.connect(self.backup)
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        W.QApplication.instance().installEventFilter(self)
        self.title = label("새 프로젝트", "name")
        self.open_btn = button(
            "파일 열기", self.open_dialog, "음원 또는 프로젝트 열기 · ⌘/Ctrl O"
        )
        self.open_btn.setObjectName("primary")
        self.save_btn = button("저장", self.save, "프로젝트 저장 · ⌘/Ctrl S")
        self.undo_btn = button("↶", lambda: self.history(False), "실행 취소")
        self.redo_btn = button("↷", lambda: self.history(True), "다시 실행")
        self.export_btn = button("내보내기", self.export)
        self.practice = button("연습 보기", self.toggle_view, toggle=True)
        self.tools = box(
            self.save_btn, self.undo_btn, self.redo_btn, self.practice, self.export_btn
        )
        self.top = box(
            label("▥  band_do", "brand"),
            self.title,
            None,
            self.open_btn,
            self.tools,
            margin=4,
            spacing=14,
        )
        self.status = label("음원 또는 저장한 프로젝트를 여세요.", "muted")
        self.progress = W.QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(180)
        self.cancel = button("작업 취소", self.abort)
        self.busy = box(self.progress, self.cancel)
        self.busy.hide()
        self.mode = combo(
            ["2트랙 · 드럼 + 반주", "4트랙 · UMX-L", "1트랙 · 분리 안 함"]
        )
        if guitar.MODEL.is_file():
            self.mode.addItem("5트랙 · 기타 분리 + TAB")
        self.mode.setToolTip(
            "5트랙은 UMX-L 설치 후 CPU에서 기타와 나머지 반주를 분리합니다."
        )
        default = self.best_mode() if audio.available(self.home / "models") else 0
        saved = self.settings.value("mode", default, type=int)
        self.mode.setCurrentIndex(saved if 0 <= saved < self.mode.count() else default)
        self.device = combo(
            ["CPU"] + (["Apple GPU · MPS"] if sys.platform == "darwin" else [])
        )
        self.expand_btn = button(
            "",
            self.expand_tracks,
            "드럼 악보와 마커를 유지하고 현재 곡의 악기를 더 나눕니다.",
        )
        self.expand_btn.setObjectName("primary")
        self.mode.currentIndexChanged.connect(self.update_device)
        self.update_device()
        self.models = button("", self.install)
        self.transcriber = combo(
            ["ADTOF · 6종", "DSP · 3종"] if adtof.BUNDLED.is_file() else ["DSP · 3종"]
        )
        self.transcriber.setAccessibleName("드럼 채보 방식")
        self.transcriber.setToolTip(
            "ADTOF는 킥·스네어·탐·하이햇·라이드·크래시를 구분합니다. 괄호는 약한 스네어 후보입니다. 비상업용 모델입니다. DSP는 킥·스네어·하이햇을 검출합니다."
        )
        if self.settings.value("transcriber") == "dsp":
            self.transcriber.setCurrentText("DSP · 3종")
        self.recent = W.QListWidget()
        self.recent.setMaximumHeight(143)
        self.recent.itemDoubleClicked.connect(
            lambda it: self.open_path(Path(it.data(Qt.ItemDataRole.UserRole)))
        )
        self.fill_recent()
        self.markers = W.QListWidget()
        self.markers.itemDoubleClicked.connect(
            lambda it: self.seek(it.data(Qt.ItemDataRole.UserRole))
        )
        self.add_marker = button("+", self.mark, "현재 위치에 마커 추가")
        self.del_marker = button("−", self.unmark, "선택한 마커 제거")
        self.side = col(
            label("라이브러리", "name"),
            label("최근 프로젝트 · 두 번 클릭", "muted"),
            self.recent,
            box(label("연습 마커", "muted"), None, self.add_marker, self.del_marker),
            (self.markers, 1),
            label("새 파일 분석 방식", "muted"),
            self.mode,
            self.device,
            self.models,
            self.expand_btn,
            label("드럼 채보 방식", "muted"),
            self.transcriber,
            label("모델은 비상업용", "muted"),
            kind="side",
            margin=12,
            spacing=10,
        )
        self.side.setFixedWidth(196)
        self.empty = col(
            None,
            label("연습할 곡을 열어 주세요", "brand"),
            label("MP3   /   WAV   /   FLAC   /   .banddo", "muted"),
            label("드럼과 반주만 필요하면 2트랙을 선택하세요."),
            label(
                "보컬·베이스는 4트랙, 기타까지 나누려면 5트랙을 선택하세요."
                if guitar.MODEL.is_file()
                else "보컬과 베이스를 따로 들으려면 4트랙을 선택하세요."
            ),
            box(button("음원 선택", self.open_dialog), None),
            None,
            margin=52,
            spacing=16,
        )
        self.empty.layout().setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack = W.QStackedWidget()
        self.stack.addWidget(self.empty)
        self.workspace = box(self.side, (self.stack, 1), spacing=12)
        self.setCentralWidget(
            col(
                self.top,
                (self.workspace, 1),
                box(self.status, None, self.busy),
                margin=13,
                spacing=10,
            )
        )
        self.setAcceptDrops(True)
        self.sync_controls()

    def fill_recent(self, new=None):
        paths = self.settings.value("recent", [], type=list)
        if new:
            paths = [str(new)] + [p for p in paths if p != str(new)][:7]
            self.settings.setValue("recent", paths)
        self.recent.clear()
        for path in paths:
            item = W.QListWidgetItem(Path(path).stem)
            item.setToolTip(path)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recent.addItem(item)

    def sync_controls(self):
        self.update_expand_button()
        self.models.setText(
            "모델 재검사"
            if audio.available(self.home / "models")
            else "UMX-L 설치 · 452 MB"
        )
        self.tools.setEnabled(bool(self.d) and not self.job)
        self.undo_btn.setEnabled(bool(self.past))
        self.redo_btn.setEnabled(bool(self.future))
        self.add_marker.setEnabled(bool(self.d))
        self.del_marker.setEnabled(bool(self.d))
        self.open_btn.setEnabled(not self.job)
        self.workspace.setEnabled(not self.job)
        self.busy.setVisible(bool(self.job))
        if self.d:
            self.title.setText(self.d["title"][:36] + ("  •" if self.dirty else ""))
            self.setWindowTitle(
                "band_do — " + self.d["title"] + (" *" if self.dirty else "")
            )

    def fail(self, e):
        self.status.setText("작업 실패 · 다시 시도할 수 있습니다.")
        W.QMessageBox.warning(
            self,
            "band_do",
            str(e)
            or ("메모리 부족" if isinstance(e, MemoryError) else type(e).__name__),
        )

    def work(self, task, done, *, allow_install=False):
        if self.job:
            return
        self.player.pause()
        self.job = Job(task, done, allow_install=allow_install)
        self.job.progress.connect(self.report)
        self.job.finished.connect(self.finished)
        self.sync_controls()
        self.report("준비 중", 0)
        self.job.start()

    def abort(self):
        if self.job:
            self.job.requestInterruption()
            self.status.setText("현재 처리 구간이 끝나면 취소합니다.")

    def report(self, msg, pct):
        self.status.setText(msg)
        self.progress.setValue(round(pct * 100))

    def finished(self):
        j = self.job
        self.job = None
        self.sync_controls()
        try:
            if j.isInterruptionRequested() or isinstance(j.error, InterruptedError):
                self.status.setText("작업 취소됨")
            elif isinstance(j.error, audio.ModelRequired) and j.allow_install:
                task, done = j.task, j.done
                self.install(lambda: self.work(task, done), str(j.error))
            elif j.error:
                self.fail(j.error)
            else:
                j.done(j.result)
                if j.notice:
                    self.status.setText(j.notice + " · " + self.status.text())
        except Exception as e:
            self.fail(e)
        finally:
            j.deleteLater()

    def update_device(self):
        self.update_expand_button()
        self.device.setEnabled(self.mode.currentIndex() == 1)
        if not self.device.isEnabled():
            self.device.setCurrentIndex(0)

    def best_mode(self):
        return MODES.index("guitar") if self.mode.count() == 4 else MODES.index("umxl")

    def expansion_target(self):
        if self.d and len(self.d["mix"]) < 4 and self.mode.currentIndex() == 1:
            return 1
        return self.best_mode()

    def update_expand_button(self):
        target = MODES[self.expansion_target()]
        count = len(audio.STEMS[target])
        self.expand_btn.setVisible(bool(self.d) and len(self.d["mix"]) < count)
        self.expand_btn.setText(f"현재 곡 {count}트랙으로 분리")
        self.expand_btn.setAccessibleName(self.expand_btn.text())

    def expand_tracks(self):
        if self.job or not self.d:
            return
        target = self.expansion_target()
        mode = MODES[target]
        device = "mps" if mode == "umxl" and self.device.currentIndex() else "cpu"
        current = self.d
        position = self.player.time

        def done(result):
            self.mode.setCurrentIndex(target)
            self.settings.setValue("mode", target)
            self.loaded(result, self.path, expanding=True)
            self.seek(position)
            self.status.setText(
                f"{len(self.tracks)}트랙 분리 완료 · 드럼 악보와 마커를 유지했습니다. 저장하면 프로젝트에 반영됩니다."
            )

        self.work(
            lambda cb: project.expand_tracks(current, self.home, mode, device, cb),
            done,
            allow_install=True,
        )

    def install(self, resume=None, reason=""):
        prompt = W.QMessageBox(self)
        prompt.setWindowTitle("UMX-L · 개인 연습용")
        prompt.setText(
            (reason + "\n설치 후 곡 분석을 이어갑니다.\n" if resume else "")
            + "Open-Unmix UMX-L · 452 MB"
            + chr(10)
            + "CC BY-NC-SA 4.0 · 비상업용 · 저작자 표시 · 동일조건 변경허락"
            + chr(10)
            + "https://zenodo.org/records/5069601"
            + chr(10)
            + "기존 파일은 SHA-256 검증 후 재사용합니다."
        )
        download = prompt.addButton(
            "확인 및 다운로드", W.QMessageBox.ButtonRole.AcceptRole
        )
        offline = prompt.addButton(
            "로컬 폴더 선택", W.QMessageBox.ButtonRole.ActionRole
        )
        prompt.addButton(W.QMessageBox.StandardButton.Cancel)
        prompt.exec()
        self.status.setText("모델 설치 취소됨 · 기존 작업을 유지합니다.")
        folder = None
        if prompt.clickedButton() == offline:
            path = W.QFileDialog.getExistingDirectory(
                self, "drums, bass, vocals, other .pth 파일이 있는 폴더"
            )
            if not path:
                return
            folder = Path(path)
        elif prompt.clickedButton() != download:
            return

        def done(_):
            if resume:
                resume()
                return
            if self.mode.currentIndex() not in (1, 3):
                self.mode.setCurrentIndex(self.best_mode())
            self.settings.setValue("mode", self.mode.currentIndex())
            self.status.setText(
                "UMX-L 준비 완료 · "
                + (
                    f"‘{self.expand_btn.text()}’ 버튼을 눌러 적용하세요."
                    if self.expand_btn.isVisible()
                    else "오프라인 사용 가능"
                )
            )

        self.work(lambda cb: audio.install(self.home / "models", cb, folder), done)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and not self.job:
            e.acceptProposedAction()

    def dropEvent(self, e):
        if not self.job:
            self.open_path(Path(e.mimeData().urls()[0].toLocalFile()))

    def open_dialog(self):
        p = W.QFileDialog.getOpenFileName(
            self,
            "음원 또는 프로젝트 열기",
            "",
            "음원 및 프로젝트 (*.wav *.mp3 *.flac *.banddo)",
        )[0]
        if p:
            self.open_path(Path(p))

    def confirm(self):
        if not self.dirty:
            return True
        buttons = W.QMessageBox.StandardButton
        r = W.QMessageBox.question(
            self,
            "변경 사항",
            "현재 프로젝트를 저장할까요?",
            buttons.Save | buttons.Discard | buttons.Cancel,
        )
        return r == buttons.Discard or (r == buttons.Save and self.save())

    def open_path(self, path):
        if self.job or not self.confirm():
            return
        try:
            existing = project.read(path) if path.suffix.lower() == ".banddo" else None
            src = Path(existing["sourceAudio"]) if existing else path
            if not src.is_file():
                p = W.QFileDialog.getOpenFileName(
                    self,
                    "원본 파일 누락 · 같은 음원 다시 연결",
                    "",
                    "음원 (*.mp3 *.flac *.wav)",
                )[0]
                if not p:
                    return
                src = Path(p)
            mode = existing["mode"] if existing else MODES[self.mode.currentIndex()]
            self.settings.setValue("mode", self.mode.currentIndex())
            dev = "mps" if self.device.currentIndex() and mode == "umxl" else "cpu"
            use_adtof = self.transcriber.currentText().startswith("ADTOF")
            self.settings.setValue("transcriber", "adtof" if use_adtof else "dsp")
            self.work(
                lambda cb: project.load_song(
                    src, self.home, mode, dev, cb, existing, use_adtof=use_adtof
                ),
                lambda result: self.loaded(result, path if existing else None),
                allow_install=True,
            )
        except Exception as e:
            self.fail(e)

    def loaded(self, result, path=None, *, expanding=False):
        self.autosave.stop()
        self.d, self.tracks, play, self.waves, hit, self.raw_tracks = result
        self.path = None if path == self.recovery else path
        if not expanding:
            self.past = self.d.pop("undo", [])
            self.future.clear()
        self.selected = None
        self.zoom = 1
        self.bar = -1
        self.dirty = expanding or path == self.recovery
        self.player.set_audio(play, self.d)
        self.player.seek(0)
        if self.path:
            self.fill_recent(path)
        if not expanding and path != self.recovery:
            self.recovery.unlink(missing_ok=True)
        self.practice.setChecked(False)
        self.side.show()
        if self.stack.count() > 1:
            old = self.stack.widget(1)
            self.stack.removeWidget(old)
            old.deleteLater()
        self.build_studio()
        self.sync()
        engine = "DSP · 킥/스네어/하이햇"
        if self.d.get("transcriber") == "adtof":
            engine = "ADTOF · 킥/스네어/탐/하이햇/심벌"
            if self.d.get("transcriptionRevision") in (2, 3, 4):
                engine = "ADTOF · 라이드/크래시 구분 · 괄호는 약한 스네어 후보"
        self.status.setText(
            ("캐시 재사용" if hit else "분석 완료")
            + f"   /   {len(self.tracks)}트랙   /   {len(self.d['events'])} 타격   /   {engine}   /   주황은 낮은 점수, 초록은 수동 편집"
        )
        if not self.d.get("tempoScore"):
            self.status.setText(
                self.status.text() + " · 템포 불확실, 기본 120 BPM 확인 필요"
            )
        if self.dirty:
            self.autosave.start()

    def build_studio(self):
        self.wave_widgets = []
        self.strips = {}
        rows = []
        self.chosen = "drums"
        for k in ["master", *self.tracks]:
            wave = Wave(self, k)
            wave.seek.connect(self.seek)
            self.wave_widgets.append(wave)
            name = label(NAMES[k], "name")
            name.setStyleSheet("color:" + COLORS[k])
            if k == "master":
                ctl = box(
                    name,
                    None,
                    button("−", lambda: self.zoom_by(0.5), "파형 축소"),
                    button("+", lambda: self.zoom_by(2), "파형 확대"),
                )
            else:
                mute = button(
                    "M", lambda key=k: self.mixer(key, "muted"), k + " 음소거", True
                )
                solo = button(
                    "S", lambda key=k: self.mixer(key, "solo"), k + " 단독 재생", True
                )
                slider = W.QSlider(Qt.Orientation.Horizontal)
                slider.setRange(0, 150)
                slider.setAccessibleName(k + " 음량")
                slider.valueChanged.connect(lambda v, key=k: self.volume(key, v))
                self.strips[k] = mute, solo, slider
                ctl = col(box(name, None, mute, solo), slider, spacing=1)
            ctl.setFixedWidth(164)
            rows.append(box(ctl, (wave, 1), spacing=12))
        self.preset = combo(
            ["믹스 선택", "전체 트랙", "Drumless", "Drums Only"]
            + (
                [
                    "Bassless",
                    "Bass Only",
                    "No Vocals",
                    "Vocals Only",
                    "No Other",
                    "Other Only",
                ]
                if "bass" in self.tracks
                else []
            )
            + (["Guitarless", "Guitar Only"] if "guitar" in self.tracks else [])
            + ["사용자 저장", "사용자 적용"],
            self.preset_selected,
        )
        self.speed = combo(
            [
                "50%",
                "60%",
                "70%",
                "75%",
                "80%",
                "85%",
                "90%",
                "95%",
                "100%",
                "110%",
                "125%",
                "150%",
            ],
            self.change_speed,
        )
        self.bpm = button("", self.edit_bpm, "전체 BPM 변경")
        self.meter = combo(
            ["4/4", "3/4", "6/8"],
            lambda _: self.set_value("meter", self.meter.currentText()),
        )
        self.quant = combo(
            GRIDS, lambda _: self.set_value("grid", self.quant.currentText())
        )
        self.page = button("페이지", lambda: self.sheet.update(), toggle=True)
        self.edit = button("그리드 편집", self.toggle_view, toggle=True)
        self.sheet = Sheet(self)
        self.sheet.seek.connect(self.seek)
        self.grid = W.QTableWidget()
        self.grid.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid.cellClicked.connect(self.cell)
        self.grid.cellDoubleClicked.connect(self.modify)
        self.grid.verticalHeader().setDefaultSectionSize(24)
        self.grid.horizontalHeader().setSectionResizeMode(
            W.QHeaderView.ResizeMode.Stretch
        )
        self.grid.setMinimumHeight(116)
        self.grid.setToolTip(
            "빈 칸 클릭 → 추가  /  음표 두 번 클릭 → 수정  /  Delete → 삭제"
        )
        self.grid.hide()
        self.details = button("음표 수정", self.modify)
        self.details.hide()
        self.position = label("", "muted")
        self.play_btn = button("▶", self.play, "재생 / 일시정지 · Space")
        self.play_btn.setObjectName("primary")
        self.play_btn.setFixedWidth(54)
        self.time = label("", "time")
        self.time.setMinimumWidth(165)
        self.metro = button("클릭", lambda: self.flip("metro"), "메트로놈", True)
        self.count = button(
            "예비박", lambda: self.flip("count"), "한 마디 예비박", True
        )
        self.loop = button("반복", lambda: self.flip("loop"), "A–B 반복 · L", True)
        self.region = label("", "muted")
        self.enhance = button(
            "제거 강화",
            self.toggle_enhancement,
            "분리 트랙 사이의 잔여음을 줄입니다. 다른 악기 음색도 바뀔 수 있습니다.",
            True,
        )
        self.enhance.setChecked(self.d.get("enhanced", False))
        self.enhance.setVisible(len(self.tracks) > 1)
        self.controls = box(
            self.preset,
            self.enhance,
            None,
            self.region,
            button("A", lambda: self.bound("a"), "구간 시작"),
            button("B", lambda: self.bound("b"), "구간 끝"),
            button("한 마디", self.loop_bar),
            self.loop,
        )
        self.mixer_panel = col(
            self.controls, *[(r, 1) for r in rows], margin=9, kind="panel", spacing=5
        )
        self.chart = combo(
            ["드럼 악보"]
            + (["베이스 TAB + 기타 코드"] if "strings" in self.d else [])
            + (["기타 TAB · 6현"] if "guitar" in self.tracks else []),
            self.select_chart,
        )
        self.chart.setToolTip(
            "5트랙에서는 분리한 기타 음을 6줄 TAB으로 표시합니다. 운지는 표준 튜닝 기준 추천입니다."
        )
        self.score_tools = box(
            self.chart,
            self.position,
            None,
            self.meter,
            self.quant,
            button("박자 설정", self.rhythm),
            self.page,
            self.details,
            self.edit,
        )
        self.notation = col(self.score_tools, (self.sheet, 2), (self.grid, 3))
        self.split = W.QSplitter(Qt.Orientation.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(self.mixer_panel)
        self.split.addWidget(self.notation)
        self.split.setSizes([345, 315])
        transport = box(
            button("◀", lambda: self.jump(-1), "이전 마디"),
            self.play_btn,
            button("■", self.stop, "정지"),
            button("▶|", lambda: self.jump(1), "다음 마디"),
            self.time,
            None,
            self.bpm,
            self.speed,
            self.metro,
            self.count,
            kind="panel",
            margin=10,
        )
        studio = col((self.split, 1), transport, spacing=9)
        self.stack.addWidget(studio)
        self.stack.setCurrentWidget(studio)

    def sync(self):
        d = self.d
        self.player.configure(d)
        self.sync_controls()
        for k, (mute, solo, slider) in self.strips.items():
            mix = d["mix"][k]
            mute.setChecked(mix["muted"])
            solo.setChecked(mix["solo"])
            slider.blockSignals(True)
            slider.setValue(round(mix["gain"] * 100))
            slider.blockSignals(False)
            slider.setToolTip(f"{slider.value()}%")
        self.bpm.setText(f"{d['bpm']:g} BPM")
        for ctl, key in [(self.meter, "meter"), (self.quant, "grid")]:
            ctl.setCurrentText(d[key])
        self.speed.setCurrentText(f"{d['speed'] * 100:.0f}%")
        for k in ["metro", "loop", "count"]:
            getattr(self, k).setChecked(d[k])
        self.region.setText(f"A  {clock(d['a'])}    B  {clock(d['b'])}")
        self.markers.clear()
        for name, t in d["markers"]:
            item = W.QListWidgetItem(clock(t) + "   " + name)
            item.setData(Qt.ItemDataRole.UserRole, t)
            self.markers.addItem(item)
        self.bar = -1
        self.refresh()

    def refresh(self):
        if not self.d:
            return
        p = self.player
        b = p.score.bar(p.time)
        if self.bar != b:
            if self.bar >= 0:
                self.selected = None
            self.bar = b
            self.position.setText(
                f"{b + 1} / {len(p.score.notes)} 마디  ·  {p.score.bpms[b]:g} BPM"
            )
            if self.edit.isChecked():
                self.fill_grid()
        self.time.setText(clock(p.time) + "  /  " + clock(self.d["duration"]))
        self.play_btn.setText("Ⅱ" if p.playing else "▶")
        if p.warning:
            self.status.setText("오디오 장치 · " + p.warning)
            p.warning = ""
        for w in self.wave_widgets:
            w.update()
        self.sheet.update()

    def zoom_by(self, factor):
        self.zoom = max(1, min(32, self.zoom * factor))
        self.refresh()

    def select_chart(self, _):
        strings = self.chart.currentIndex() > 0
        if strings:
            self.edit.setChecked(False)
            self.status.setText(
                "기타 TAB · 위에서부터 1~6번 줄 · 숫자는 추천 프렛 · 표준 튜닝 · 추정 초안"
                if self.chart.currentIndex() == 2
                else "베이스 TAB · 기타 코드는 반주와 베이스에서 추정 · 운지 숫자는 6→1번 줄, x는 뮤트"
            )
        else:
            self.status.setText("드럼 악보 · 괄호는 약한 스네어 후보")
        self.edit.setVisible(not strings)
        self.quant.setVisible(not strings)
        self.toggle_view()
        self.sheet.update()

    def toggle_view(self):
        practice = self.practice.isChecked()
        self.side.setVisible(not practice)
        self.score_tools.setVisible(not practice)
        editing = self.edit.isChecked() and not practice
        self.grid.setVisible(editing)
        self.details.setVisible(editing)
        if editing:
            self.fill_grid()

    def play(self):
        try:
            if self.player.playing:
                self.player.pause()
            else:
                self.player.play()
        except Exception as e:
            self.fail(e)

    def stop(self):
        self.player.pause()
        self.seek(0)

    def seek(self, t):
        self.player.seek(t)
        self.refresh()

    def jump(self, n):
        s = self.player.score
        self.seek(s.starts[max(0, min(len(s.notes) - 1, self.bar + n))])

    def flip(self, k):
        self.set_value(k, not self.d[k])

    def bound(self, k):
        t = self.player.time
        if (k == "a" and t >= self.d["b"] - 0.02) or (
            k == "b" and t <= self.d["a"] + 0.02
        ):
            self.status.setText("B는 A보다 뒤에 있어야 합니다.")
            return
        self.set_value(k, t)

    def loop_bar(self):
        a, b = self.player.score.starts[self.bar : self.bar + 2]
        self.d.update(a=a, b=min(b, self.d["duration"]), loop=True)
        self.seek(a)
        self.changed()

    def change_speed(self, _):
        rate = float(self.speed.currentText()[:-1]) / 100
        if rate == self.d["speed"]:
            return
        pos = self.player.time
        self.speed.setCurrentText(f"{self.d['speed'] * 100:.0f}%")

        def done(tracks):
            self.d["speed"] = rate
            self.player.set_audio(tracks, self.d)
            self.player.seek(pos)
            self.changed()
            self.status.setText("피치 유지 · 속도 변경 완료")

        self.work(lambda cb: stretch(self.tracks, rate, cb), done)

    def toggle_enhancement(self):
        enabled = self.enhance.isChecked()
        self.enhance.setChecked(not enabled)
        pos = self.player.time

        def done(result):
            self.tracks, play, self.waves = result
            self.d["enhanced"] = enabled
            self.enhance.setChecked(enabled)
            self.player.set_audio(play, self.d)
            self.player.seek(pos)
            for wave in self.wave_widgets:
                wave.path = None
            self.changed()
            self.status.setText(
                "제거 강화 적용 · 음소거와 단독 재생, WAV 출력에 반영됩니다."
                if enabled
                else "기본 분리로 복원했습니다."
            )

        self.work(
            lambda cb: project.prepare_mix(
                self.raw_tracks, enabled, self.d["speed"], cb
            ),
            done,
        )

    def mixer(self, key, which):
        self.chosen = key
        m = self.d["mix"][key]
        m[which] = not m[which]
        self.changed()

    def volume(self, k, v):
        self.chosen = k
        self.d["mix"][k]["gain"] = v / 100
        self.strips[k][2].setToolTip(f"{v}%")
        self.player.levels = gains(self.d["mix"])
        self.changed(False)

    def preset_selected(self, _):
        preset = self.preset.currentText()
        self.preset.setCurrentIndex(0)
        if preset == "사용자 저장":
            self.d["preset"] = deepcopy(self.d["mix"])
        elif preset == "사용자 적용":
            if "preset" not in self.d:
                self.status.setText("사용자 믹스를 먼저 저장하세요.")
                return
            self.d["mix"] = deepcopy(self.d["preset"])
        elif preset != "믹스 선택":
            for key, val in self.d["mix"].items():
                val.update(
                    muted=(preset == "Drumless" and key == "drums")
                    or (preset == "Bassless" and key == "bass")
                    or (preset == "Guitarless" and key == "guitar")
                    or (preset == "No Vocals" and key == "vocals")
                    or (preset == "No Other" and key == "other")
                    or (preset.endswith(" Only") and key != preset.split()[0].lower()),
                    solo=False,
                    gain=1.0,
                )
        self.changed()

    def closeEvent(self, e):
        if self.job:
            self.abort()
            e.ignore()
            return
        if not self.confirm():
            e.ignore()
            return
        W.QApplication.instance().removeEventFilter(self)
        self.player.close()
        self.autosave.stop()
        if self.d:
            self.recovery.unlink(missing_ok=True)
        e.accept()

    def changed(self, full=True):
        self.dirty = True
        self.autosave.start()
        if full:
            self.sync()
        else:
            self.sync_controls()

    def backup(self):
        if self.dirty:
            try:
                project.save(self.recovery, self.d, self.past)
            except Exception as e:
                self.fail(e)

    def save(self):
        if not self.d:
            return False
        p = (
            self.path
            or W.QFileDialog.getSaveFileName(
                self,
                "프로젝트 저장",
                str(Path(self.d["sourceAudio"]).with_suffix(".banddo")),
                "band_do (*.banddo)",
            )[0]
        )
        if not p:
            return False
        p = Path(p)
        if p.suffix.lower() != ".banddo":
            p = Path(str(p) + ".banddo")
        try:
            project.save(p, self.d, self.past)
            self.path = p
            self.dirty = False
            self.recovery.unlink(missing_ok=True)
            self.fill_recent(p)
            self.sync_controls()
            self.status.setText("저장 완료 · " + p.name)
            return True
        except Exception as e:
            self.fail(e)
            return False

    def snapshot(self):
        return deepcopy({k: self.d[k] for k in project.EDIT_FIELDS})

    def remember(self):
        self.past.append(self.snapshot())
        self.past = self.past[-40:]
        self.future.clear()

    def history(self, redo):
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if not src:
            return
        dst.append(self.snapshot())
        self.d.update(src.pop())
        self.selected = None
        self.changed()

    def set_value(self, k, v):
        if k in ("meter", "grid", "bpm"):
            self.remember()
        self.d[k] = v
        self.changed()

    def mark(self):
        t = self.player.time
        name, ok = W.QInputDialog.getText(self, "연습 마커", "구간 이름")
        if ok and name.strip():
            self.remember()
            self.d["markers"].append([name.strip(), min(t, self.d["duration"])])
            self.changed()

    def unmark(self):
        i = self.markers.currentRow()
        if i >= 0:
            self.remember()
            self.d["markers"].pop(i)
            self.changed()

    def edit_bpm(self):
        bpm = self.number(self.d["bpm"], 30, 300, 2)
        adjust = box(
            button("½ 속도", lambda: bpm.setValue(bpm.value() / 2)),
            button("두 배", lambda: bpm.setValue(bpm.value() * 2)),
        )
        if self.form(
            "전체 BPM 변경",
            [
                ("전체 곡", bpm),
                ("박자 보정", adjust),
                ("", label("마디별 템포 변경도 초기화됩니다.")),
            ],
        ):
            self.remember()
            self.d.update(bpm=bpm.value(), tempos={})
            self.changed()

    def form(self, title, fields):
        dialog = W.QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(365)
        layout = W.QFormLayout(dialog)
        for name, widget in fields:
            layout.addRow(name, widget)
        buttons = W.QDialogButtonBox(
            W.QDialogButtonBox.StandardButton.Ok
            | W.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        return dialog.exec()

    def number(self, value, lo, hi, decimals=3):
        widget = W.QDoubleSpinBox()
        widget.setDecimals(decimals)
        widget.setRange(lo, hi)
        widget.setSingleStep(0.01 if decimals else 1)
        widget.setValue(value)
        return widget

    def rhythm(self):
        b = self.bar
        d = self.d
        offset = self.number(d["offset"], 0, max(0, d["duration"] - 0.001))
        bpm = self.number(self.player.score.bpms[b], 30, 300, 2)
        threshold = self.number(d["threshold"], 0, 1, 2)
        title = W.QLineEdit(d["title"])
        artist = W.QLineEdit(d["artist"])
        if self.form(
            "악보 설정",
            [
                ("곡 제목", title),
                ("아티스트", artist),
                ("첫 마디 시작 (초)", offset),
                (f"{b + 1}마디부터 BPM", bpm),
                ("최소 검출 점수", threshold),
            ],
        ):
            self.remember()
            if b:
                d["tempos"][str(b)] = bpm.value()
            else:
                d["bpm"] = bpm.value()
            d.update(
                title=title.text(),
                artist=artist.text(),
                threshold=threshold.value(),
                offset=offset.value(),
            )
            self.changed()

    def fill_grid(self):
        s = self.player.score
        grid = self.grid
        grid.clearContents()
        grid.setRowCount(len(KIT))
        grid.setColumnCount(s.length // s.step)
        grid.setVerticalHeaderLabels(list(KIT))
        grid.setHorizontalHeaderLabels([str(i + 1) for i in range(grid.columnCount())])
        for tick, events in s.notes[self.bar].items():
            for note in events:
                item = W.QTableWidgetItem(
                    ("◆" if note["manuallyEdited"] else "●") + note["sticking"]
                )
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setForeground(
                    QColor("#ffbc6d" if note["confidence"] < 0.4 else "#66e0bd")
                )
                item.setData(Qt.ItemDataRole.UserRole, note["id"])
                item.setToolTip(
                    f"강도 {note['velocity']} · 점수 {note['confidence']:.2f}"
                )
                grid.setItem(list(KIT).index(note["instrument"]), tick // s.step, item)

    def cell(self, row, c):
        self.player.pause()
        item = self.grid.item(row, c)
        s = self.player.score
        t = min(s.time(self.bar, c * s.step), self.d["duration"] - 0.00001)
        if item:
            self.selected = item.data(Qt.ItemDataRole.UserRole)
        else:
            self.remember()
            note = event(list(KIT)[row], max(0, t))
            note["durationTicks"] = s.step
            self.d["events"].append(note)
            self.selected = note["id"]
            self.changed()
        self.seek(t)

    def delete(self):
        if self.selected and self.edit.isChecked() and not self.practice.isChecked():
            self.remember()
            self.d["events"] = [e for e in self.d["events"] if e["id"] != self.selected]
            self.selected = None
            self.changed()

    def modify(self, *args):
        e = next((e for e in self.d["events"] if e["id"] == self.selected), None)
        if e is None:
            self.status.setText("그리드에서 음표를 먼저 선택하세요.")
            return
        name = combo(KIT)
        name.setCurrentText(e["instrument"])
        vel = self.number(e["velocity"], 1, 127, 0)
        hand = combo(["", "R", "L"])
        hand.setCurrentText(e["sticking"])
        time = self.number(e["onsetSeconds"], 0, self.d["duration"])
        duration = combo(GRIDS)
        duration.setCurrentIndex(list(GRIDS.values()).index(e["durationTicks"]))
        accent = W.QCheckBox()
        accent.setChecked(bool(e["articulation"]))
        if self.form(
            "음표 수정",
            [
                ("악기", name),
                ("위치 (초)", time),
                ("길이", duration),
                ("강도", vel),
                ("스티킹", hand),
                ("악센트", accent),
            ],
        ):
            self.remember()
            e.update(
                instrument=name.currentText(),
                onsetSeconds=min(self.d["duration"], time.value()),
                durationTicks=GRIDS[duration.currentText()],
                velocity=int(vel.value()),
                sticking=hand.currentText(),
                articulation="accent" if accent.isChecked() else "",
                manuallyEdited=True,
            )
            self.seek(e["onsetSeconds"])
            self.changed()

    def export(self):
        from .export import export_file, formats_for

        choices = formats_for(self.d)
        formats = combo(choices)
        if self.chart.currentIndex() == 1:
            formats.setCurrentText("Bass TAB + Guitar PDF")
        elif self.chart.currentIndex() == 2:
            formats.setCurrentText("Guitar TAB PDF")
        orientation = combo(["세로", "가로"])
        sticks = W.QCheckBox()
        sticks.setChecked(True)
        cols = combo(["큰 악보 · 한 마디", "기본 · 두 마디", "작은 악보 · 세 마디"])
        cols.setCurrentIndex(1)
        gap = self.number(12, 0, 80, 0)
        if not self.form(
            "내보내기",
            [
                ("형식", formats),
                ("PDF 방향", orientation),
                ("PDF 스티킹", sticks),
                ("PDF 크기", cols),
                ("PDF 단 간격", gap),
            ],
        ):
            return
        kind = formats.currentText()
        ext = choices[kind]
        name = Path(self.d["sourceAudio"]).stem + " - " + kind + ext
        p = W.QFileDialog.getSaveFileName(
            self, "내보내기", name, "출력 (*" + ext + ")"
        )[0]
        if not p:
            return
        if not p.lower().endswith(ext):
            p += ext
        opts = (
            bool(orientation.currentIndex()),
            sticks.isChecked(),
            cols.currentIndex() + 1,
            int(gap.value()),
        )
        try:
            if (self.home / "cache").resolve() in Path(p).resolve().parents:
                raise ValueError("분리 캐시 바깥에 저장하세요.")
            msg = export_file(kind, Path(p), self.d, self.tracks, opts)
            self.status.setText(msg)
        except Exception as e:
            self.fail(e)

    def eventFilter(self, watched, e):
        from PySide6.QtCore import QEvent

        if (
            e.type() == QEvent.Type.KeyPress
            and isinstance(watched, W.QWidget)
            and watched.window() is self
            and self.d
            and not self.job
            and e.key()
            in (
                Qt.Key.Key_Space,
                Qt.Key.Key_Delete,
                Qt.Key.Key_Backspace,
                Qt.Key.Key_Left,
                Qt.Key.Key_Right,
            )
            and not isinstance(watched, (W.QLineEdit, W.QAbstractSpinBox))
        ):
            self.keyPressEvent(e)
            return True
        return super().eventFilter(watched, e)

    def keyPressEvent(self, e):
        if self.job or isinstance(
            W.QApplication.focusWidget(), (W.QLineEdit, W.QAbstractSpinBox)
        ):
            return super().keyPressEvent(e)
        key = e.key()
        mod = e.modifiers()
        ctrl = mod & (
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier
        )
        K = Qt.Key
        if ctrl and key == K.Key_O:
            self.open_dialog()
            return
        if not self.d:
            return super().keyPressEvent(e)
        if ctrl:
            if key == K.Key_S:
                self.save()
            elif key == K.Key_Z:
                self.history(bool(mod & Qt.KeyboardModifier.ShiftModifier))
            else:
                return super().keyPressEvent(e)
        elif key == K.Key_Space:
            self.play()
        elif key in (K.Key_Left, K.Key_Right):
            self.seek(self.player.time + (2 if key == K.Key_Right else -2))
        elif key in (K.Key_M, K.Key_S):
            self.mixer(self.chosen, "solo" if key == K.Key_S else "muted")
        elif key == K.Key_L:
            self.flip("loop")
        elif key in (K.Key_Delete, K.Key_Backspace):
            self.delete()
        else:
            return super().keyPressEvent(e)


def main():
    app = W.QApplication(sys.argv)
    app.setApplicationName("band_do")
    app.setStyle("Fusion")
    home = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppLocalDataLocation
    )
    if sys.argv[1:2] == ["--smoke-test"]:
        import tempfile

        from .smoke import smoke

        with tempfile.TemporaryDirectory() as tmp:
            window = Window(tmp)
            window.show()
            return smoke(app, window, sys.argv[2] if len(sys.argv) > 2 else None)
    window = Window(home)
    window.show()
    if (
        window.recovery.exists()
        and W.QMessageBox.question(
            window, "자동 저장 복구", "마지막 작업을 복구할까요?"
        )
        == W.QMessageBox.StandardButton.Yes
    ):
        window.open_path(window.recovery)
    elif len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        window.open_path(Path(sys.argv[1]))
    return app.exec()
