ARG BUILD_FROM=ghcr.io/home-assistant/base:latest
FROM ${BUILD_FROM}

# Python + requests (Alpine-based Home Assistant base image)
RUN apk add --no-cache python3 py3-requests

WORKDIR /app
COPY octopus_prices.py /app/octopus_prices.py
COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD [ "/run.sh" ]
