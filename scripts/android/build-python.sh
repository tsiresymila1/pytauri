#!/bin/sh
# Cross-compile CPython 3.14 and its C dependencies for Android arm64 (API 24).
#
# Output: $PYROOT, the Python root that `pytauri-next android build --python-root` expects
# (lib/python3.14/ with lib-dynload, lib/libpython3.14.so), plus the dependency libraries
# renamed `*_python.so` so they do not clash with system libraries in the APK.
#
# usage: ANDROID_NDK_HOME=... scripts/android/build-python.sh [work-dir]
#   work-dir: default ~/.cache/pytauri-android (sources and builds; can be large, ~3 GB)
# Needs: a C toolchain on the host (for the build-python host interpreter), make, curl, tar.
set -eu

PY=3.14.4
OPENSSL=3.0.19
BZIP2=1.0.8
FFI=3.4.4
XZ=5.4.6
ZSTD=1.5.7
SQLITE=3500400   # sqlite 3.50.4

: "${ANDROID_NDK_HOME:?set ANDROID_NDK_HOME to the NDK root (e.g. .../ndk/28.2.13676358)}"
API=24
WORK="${1:-$HOME/.cache/pytauri-android}"
SRC="$WORK/src"
HOST_BUILD="$WORK/host-python"
DEPS="$WORK/prefix"
PYBUILD="$WORK/cross-python"
PYROOT="$WORK/pyroot"

export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"  # OpenSSL reads this name
TOOLCHAIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/$(uname -s | tr A-Z a-z)-x86_64/bin"
CLANG="$TOOLCHAIN/aarch64-linux-android$API-clang"
[ -x "$CLANG" ] || { echo "no NDK clang at $CLANG" >&2; exit 1; }
JOBS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"

# cross tools: only for the Android steps (the host interpreter must use the host compiler)
android_env() {
    export CC="$CLANG" AR="$TOOLCHAIN/llvm-ar" RANLIB="$TOOLCHAIN/llvm-ranlib" STRIP="$TOOLCHAIN/llvm-strip"
}

fetch() { # url dir
    name="$(basename "$1")"
    [ -f "$SRC/$name" ] || curl -fL --retry 3 -o "$SRC/$name" "$1"
    [ -d "$SRC/$2" ] || tar -xf "$SRC/$name" -C "$SRC"
    [ -d "$SRC/$2" ] || { echo "tarball $name did not extract to $2" >&2; exit 1; }
}

mkdir -p "$SRC" "$DEPS"

# --- 1. host interpreter: needed to run the freeze/compile steps of the cross build
fetch "https://www.python.org/ftp/python/$PY/Python-$PY.tgz" "Python-$PY"
if [ ! -x "$HOST_BUILD/python.exe" ]; then
    rm -rf "$HOST_BUILD" && cp -R "$SRC/Python-$PY" "$HOST_BUILD"
    (cd "$HOST_BUILD" && env -u CC -u AR -u RANLIB -u STRIP ./configure --without-ensurepip >/dev/null \
        && env -u CC -u AR -u RANLIB -u STRIP make -j"$JOBS" python.exe >/dev/null)
fi
android_env

# --- 2. dependencies for Android
dep() { # name url dir configure-args...
    name="$1"; url="$2"; dir="$3"; shift 3
    [ -f "$DEPS/.$name.done" ] && return 0
    fetch "$url" "$dir"
    (cd "$SRC/$dir" && "$@")
    (cd "$SRC/$dir" && make -j"$JOBS" >/dev/null && make install >/dev/null)
    touch "$DEPS/.$name.done"
}

# shared OpenSSL, renamed by the copy step below
if [ ! -f "$DEPS/.openssl.done" ]; then
    fetch "https://github.com/openssl/openssl/releases/download/openssl-$OPENSSL/openssl-$OPENSSL.tar.gz" "openssl-$OPENSSL"
    (cd "$SRC/openssl-$OPENSSL" && ./Configure linux-aarch64 -D__ANDROID_API__=$API shared no-tests --prefix="$DEPS" --openssldir="$DEPS/ssl" >/dev/null \
        && make -j"$JOBS" >/dev/null && make install_sw >/dev/null)
    touch "$DEPS/.openssl.done"
fi

# bzip2 and zstd: no autoconf; build only the static libs, install them by hand (never `make install`)
if [ ! -f "$DEPS/lib/libbz2.a" ]; then
    fetch "https://sourceware.org/pub/bzip2/bzip2-$BZIP2.tar.gz" "bzip2-$BZIP2"
    (cd "$SRC/bzip2-$BZIP2" && make -j"$JOBS" libbz2.a CC="$CC" AR="$AR" RANLIB="$RANLIB" CFLAGS="-fPIC -O2 -D_FILE_OFFSET_BITS=64" >/dev/null \
        && cp libbz2.a "$DEPS/lib/" && cp bzlib.h "$DEPS/include/")
fi

# static trampolines need a temp exec file that Android does not provide
dep libffi "https://github.com/libffi/libffi/releases/download/v$FFI/libffi-$FFI.tar.gz" "libffi-$FFI" \
    ./configure --host=aarch64-linux-android --prefix="$DEPS" --disable-shared --enable-static --disable-exec-static-tramp

dep xz "https://github.com/tukaani-project/xz/releases/download/v$XZ/xz-$XZ.tar.gz" "xz-$XZ" \
    ./configure --host=aarch64-linux-android --prefix="$DEPS" --disable-shared --enable-static --disable-xz --disable-xzdec --disable-lzmadec --disable-lzmainfo --disable-scripts --disable-doc

if [ ! -f "$DEPS/lib/libzstd.a" ]; then
    fetch "https://github.com/facebook/zstd/releases/download/v$ZSTD/zstd-$ZSTD.tar.gz" "zstd-$ZSTD"
    (cd "$SRC/zstd-$ZSTD/lib" && make -j"$JOBS" libzstd.a CC="$CC" AR="$AR" CFLAGS="-fPIC -O2" >/dev/null \
        && cp libzstd.a "$DEPS/lib/" && cp zstd.h zdict.h zstd_errors.h "$DEPS/include/")
fi

dep sqlite "https://www.sqlite.org/2025/sqlite-autoconf-$SQLITE.tar.gz" "sqlite-autoconf-$SQLITE" \
    ./configure --host=aarch64-linux-android --prefix="$DEPS" --disable-shared --enable-static

# --- 3. cross-compile CPython
if [ ! -f "$PYBUILD/Makefile" ]; then
    rm -rf "$PYBUILD" && cp -R "$SRC/Python-$PY" "$PYBUILD"
fi
(cd "$PYBUILD" && [ -f libpython3.14.so ] || {
    # only the Android prefix for pkg-config: the host's libffi headers break the cross build
    PKG_CONFIG_LIBDIR="$DEPS/lib/pkgconfig" ./configure --host=aarch64-linux-android --build="$(./config.guess)" \
        --with-build-python="$HOST_BUILD/python.exe" \
        --without-ensurepip --enable-shared --without-static-libpython \
        --with-openssl="$DEPS" \
        CFLAGS="-D__BIONIC_NO_PAGE_SIZE_MACRO -I$DEPS/include" \
        LDFLAGS="-Wl,--build-id=sha1 -Wl,--no-rosegment -Wl,-z,max-page-size=16384 -lm -L$DEPS/lib" \
        PKG_CONFIG="pkg-config --define-prefix" >/dev/null
    make -j"$JOBS" >/dev/null
})

# --- 4. the Python root: stdlib, lib-dynload, libpython
rm -rf "$PYROOT" && make -C "$PYBUILD" install prefix="$PYROOT" >/dev/null
cp "$PYBUILD/libpython3.14.so" "$PYROOT/lib/" 2>/dev/null || true
# not needed by an app: test suites, GUI and tooling packages (same list as pytauri-next bundles)
for d in test idlelib tkinter turtledemo ensurepip lib2to3 __pycache__; do
    find "$PYROOT/lib/python3.14" -name "$d" -type d -prune -exec rm -rf {} +
done
find "$PYROOT/lib/python3.14/lib-dynload" \( -name '_tkinter*' -o -name '_test*' -o -name '_xxtestfuzz*' \) -delete
for lib in libcrypto libssl; do
    [ -f "$DEPS/lib/$lib.so" ] && cp "$DEPS/lib/$lib.so" "$PYROOT/lib/${lib}_python.so"
done

echo "python root: $PYROOT"
echo "stdlib: $(du -sh "$PYROOT/lib/python3.14" | cut -f1)"
