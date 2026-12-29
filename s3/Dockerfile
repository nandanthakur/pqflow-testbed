# MinIO no longer publishes images, so this builds the release that pqflow is tested with. The first `./testbed run` takes
# some minutes longer for it.
FROM golang:1.21-bookworm AS build
ARG MINIO_RELEASE=RELEASE.2024-01-16T16-07-38Z
RUN git clone --quiet --depth 1 --branch "$MINIO_RELEASE" https://github.com/minio/minio /minio
WORKDIR /minio
RUN CGO_ENABLED=0 go build -trimpath -o /usr/local/bin/minio .

FROM debian:bookworm-slim
COPY --from=build /usr/local/bin/minio /usr/local/bin/minio
ENTRYPOINT ["minio"]
