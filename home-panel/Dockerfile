FROM python:3.13-alpine
WORKDIR /panel
RUN pip install --no-cache-dir --disable-pip-version-check websockets==15.0.1
COPY panel.py radar.py advisor.py index.html ./
CMD ["python", "-u", "panel.py"]
