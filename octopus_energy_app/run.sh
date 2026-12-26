#!/usr/bin/with-contenv bashio

bashio::log.info "Starting Octopus Energy electricity price service ..."

# Credentials from the app options (config.yaml) -> environment variables
export OCTOPUS_EMAIL="$(bashio::config 'email')"
export OCTOPUS_PASSWORD="$(bashio::config 'password')"
export OCTOPUS_ACCOUNT_NUMBER="$(bashio::config 'accountNumber')"

exec python3 -u /app/octopus_prices.py
