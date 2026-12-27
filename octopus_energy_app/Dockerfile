ARG BUILD_FROM=ghcr.io/home-assistant/base:latest
FROM ${BUILD_FROM}

# Python + requests, time zone data for German local time (Alpine-based Home Assistant base image)
RUN apk add --no-cache python3 py3-requests tzdata

WORKDIR /app
COPY octopus_prices.py /app/octopus_prices.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD [ "/run.sh" ]
