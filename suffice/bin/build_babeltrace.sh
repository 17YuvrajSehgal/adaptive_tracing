#!/usr/bin/env bash
# Build babeltrace2 2.1.3 WITH Python bindings into /scratch/yuvraj17/bt213.
#
# Why: the installed babeltrace at /scratch/yuvraj17/local is 2.0.4 and CANNOT read
# the dataset's CTF 2 metadata ("Invalid metadata version found in plain text signature").
# A 2.1.3 tree is already built at ~/.local/babeltrace but was configured WITHOUT
# --enable-python-bindings, so `import bt2` resolves to the old 2.0.4 bindings.
#
# This builds out-of-tree so the existing working CLI at
# ~/.local/babeltrace/src/cli/babeltrace2 is left untouched.
set -euo pipefail

ORIG="$HOME/.local/babeltrace"
SRC=/scratch/yuvraj17/bt213-src        # in-tree copy; the original stays configured+built
PREFIX=/scratch/yuvraj17/bt213

export PATH="$HOME/.local/bin:$PATH"          # swig 4.1.1 lives here
command -v swig >/dev/null || { echo "FATAL: swig not on PATH"; exit 1; }

echo "=== python dev headers ==="
PYINC="$(python3 -c 'import sysconfig; print(sysconfig.get_paths()["include"])')"
echo "include dir: $PYINC"
if [[ ! -f "$PYINC/Python.h" ]]; then
    echo "FATAL: Python.h not found -> cannot build python bindings"
    exit 2
fi
python3 -c 'import sysconfig; print("ok python", sysconfig.get_python_version())'

echo "=== copy source tree (autotools refuses out-of-tree against a configured srcdir) ==="
if [[ ! -d "$SRC" ]]; then
    cp -a "$ORIG" "$SRC"
    ( cd "$SRC" && make distclean >/dev/null 2>&1 || true )
fi

echo "=== configure ==="
cd "$SRC"
if [[ ! -f config.status ]] || ! grep -q 'enable-python-bindings' config.log 2>/dev/null; then
    ./configure \
        --prefix="$PREFIX" \
        --enable-python-bindings \
        --disable-debug-info \
        --disable-man-pages \
        --disable-Werror \
        PYTHON="$(command -v python3)" \
        PYTHON_CONFIG="$(command -v python3-config || echo '')"
fi

echo "=== make ==="
nice -n 19 make -j"${BUILD_JOBS:-16}"

echo "=== make install ==="
nice -n 19 make install

echo "=== verify ==="
"$PREFIX/bin/babeltrace2" --version | head -1
PYSITE="$(find "$PREFIX" -name 'bt2' -maxdepth 6 -type d | head -1)"
echo "bt2 package: $PYSITE"
PYTHONPATH="$(dirname "$PYSITE")" python3 -c 'import bt2; print("bt2 import OK")'
echo
echo "USE THIS ENV:"
echo "  export PATH=$PREFIX/bin:\$PATH"
echo "  export LD_LIBRARY_PATH=$PREFIX/lib:\$LD_LIBRARY_PATH"
echo "  export PYTHONPATH=$(dirname "$PYSITE"):\$PYTHONPATH"
