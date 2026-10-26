FROM ubuntu:20.04 as shell-ready
MAINTAINER zap

ENV TZ=Europe/Moscow
ENV DEBIAN_FRONTEND=noninteractive

# nano to edit files inside (debug)
# mc easily navigate files inside (debug)
# inetutils-ping seems to be good also
RUN apt-get update && \
    apt-get install -q -y nano mc inetutils-ping

FROM shell-ready as python-ready

# pip is required because we use Ubuntu based distro without initial python support
RUN apt-get -q -y install \
    python3.8 python3-pip

RUN mkdir -p /app/service_data
COPY ./z5r.ini /app/service_data/
COPY src/sql/Create_z5r.sql /app/service_data/

WORKDIR /app
COPY . .

RUN python3 -m pip install --upgrade pip && \
    python3 -m pip install -r requirements.txt && \
    python3 -m pip install -r requirements-test.txt

FROM python-ready

CMD ["python3", "src/httpd.py", "-r"]
