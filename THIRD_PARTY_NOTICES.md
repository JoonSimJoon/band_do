# band_do 0.1.5
The application code is MIT. Third-party components retain their own licenses.
See licenses/ in this distribution for texts and models/OPEN_UNMIX_LICENSE for the inference adaptation.

| Component | Purpose | License / source |
|---|---|---|
| Python 3.12 | runtime | [PSF](https://www.python.org/downloads/source/) |
| Qt, PySide6 Essentials, Shiboken 6.12.1 | native interface, PDF | [LGPL 3](https://download.qt.io/official_releases/QtForPython/) · [Qt sources](https://download.qt.io/official_releases/qt/) |
| NumPy 2.3.5, SciPy 1.18.1 | DSP | [BSD](https://github.com/numpy/numpy) · [BSD](https://github.com/scipy/scipy) |
| PyTorch 2.8.0 | local inference | [BSD-style](https://github.com/pytorch/pytorch/tree/v2.8.0) |
| sounddevice 0.5.6, PortAudio 19 | playback | [MIT](https://github.com/spatialaudio/python-sounddevice) · [PortAudio license](https://github.com/PortAudio/portaudio) |
| soundfile 0.14.0, libsndfile 1.2.2 | decoding, WAV | [BSD](https://github.com/bastibe/python-soundfile) · [LGPL 2.1+](https://github.com/libsndfile/libsndfile/tree/1.2.2) |
| Mido 1.3.3 | MIDI | [MIT](https://github.com/mido/mido) |
| certifi | CA certificates | [MPL 2.0](https://github.com/certifi/python-certifi) |
| Open-Unmix | adapted network and ratio masks | [MIT](https://github.com/sigsep/open-unmix-pytorch), Copyright 2019 Inria (Fabian-Robert Stöter, Antoine Liutkus) |
| PyInstaller | bootloader | [GPL with distribution exception](https://pyinstaller.org/en/stable/license.html) |

Qt and libsndfile are dynamically loaded. Users may replace them with interface-compatible builds and reverse engineer for debugging modifications. On macOS, replace the library in Contents/Frameworks and re-sign the modified bundle locally. On Windows use the corresponding _internal directory. This distribution imposes no further restrictions on those rights.

Optional UMX-L weights by the Open-Unmix team are downloaded separately, unchanged, from [Zenodo](https://doi.org/10.5281/zenodo.5069601). They are subject to [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), including attribution, noncommercial use and share-alike. They are excluded from the application license and installer.

The noncommercial builds with five-class transcription include the unmodified
[ADTOF Frame_RNN_adtofAll_0 checkpoint](https://github.com/MZehren/ADTOF/tree/b3968fb332f69b65ee07c089fc62f436503755db/adtof/models)
by M. Zehren, M. Alunno and P. Bientinesi, [Signals, 2023](https://doi.org/10.3390/signals4040042).
The checkpoint is separate from the MIT application code. It is licensed under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Use it only for noncommercial purposes, retain attribution and share adaptations under the same license.
See licenses/ADTOF-CC-BY-NC-SA-4.0.txt and models/adtof.json.

## band_do guitar model

The optional band_do guitar mask and pitch model (guitar.npz, v1) was trained
locally from a subset of [NSynth](https://magenta.tensorflow.org/datasets/nsynth),
Jesse Engel, Cinjon Resnick, Adam Roberts, Sander Dieleman, Mohammad Norouzi,
Douglas Eck and Karen Simonyan, 2017, [paper](https://arxiv.org/abs/1704.01279).
The dataset is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
We converted isolated notes to spectrograms and combined them into synthetic
mixtures for mask and pitch training. No NSynth recordings are bundled.
The band_do guitar weights are provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The separate UMX-L and ADTOF restrictions still apply to those models.
