# Face Recognition Security Demo

Names known people on the laptop's webcam, sounds an alert, saves their visits and counts visitors. For demo use only, with people who agreed to take part.

## Start the app

First time only: follow the set-up steps under [For the developer](#for-the-developer).

Double-click `Start Face Recognition.bat`. It takes a few seconds to open.

1. **People:** choose **Add a person** and give a name, a group and 2 to 5 clear photos of that person alone.
2. **Live:** press **Start**. Known people show in green with their name; everyone else shows as "Unknown".
3. **History:** see saved visits and daily totals, and delete visits.

The alert sound plays while a known person is in view and for 10 seconds after the last one leaves. **Stop** ends it at once.

## Where data is kept

Everything is in `C:\Users\<your name>\FaceRecognitionDemo`, outside this project folder. The file is not encrypted by the app, so use a Windows password and device encryption. Do not share that folder or `face-demo-photos`.

## Limits

- A photo held up to the camera can fool it, so never use it to unlock doors or control entry.
- Age and gender for unknown people are estimates.
- The FastFace model is for demo and research use only.

## Models

| Model | Job | Published licence |
|---|---|---|
| YuNet | Finds faces | MIT |
| SFace | Recognises known people | Apache 2.0 |
| FastFace | Estimates age and gender | Apache 2.0, but some training photos were for research use only |

## For the developer

Set up on a Windows computer with Python 3.13. The last command downloads the three model files (53 MB) and checks them:

    py -3.13 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m facedemo.get_models

Automatic tests (three are skipped without a `face-demo-photos` folder, which is private and not included):

    .venv\Scripts\python -m pytest

Accuracy tests with real people:

    .venv\Scripts\python -m facedemo.check codes
    .venv\Scripts\python -m facedemo.check calibrate
    .venv\Scripts\python -m facedemo.check test
    .venv\Scripts\python -m facedemo.check report

The approved documents are in `docs`. The `feasibility` folder holds the early speed and webcam tests.
