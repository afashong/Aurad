FROM alpine:3.19
# Pre-install backup tools so the container needs no internet at runtime.
# apk add at container startup (the original entrypoint pattern) fails on
# airgapped servers because dl-cdn.alpinelinux.org is unreachable.
RUN apk add --no-cache dcron tar gzip
