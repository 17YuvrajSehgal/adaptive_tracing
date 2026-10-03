# Source this before anything that touches CTF.
#
# WHY THIS FILE EXISTS: /scratch/yuvraj17/local holds babeltrace 2.0.4, which CANNOT read
# the dataset's CTF 2 metadata, and it is ahead of us on the default PATH/LD_LIBRARY_PATH.
# Its libbabeltrace2.so will be picked up by the 2.1.3 binary and produce
#   undefined symbol: bt_get_greatest_operative_mip_version_with_restriction
# unless 2.1.3's lib dir comes FIRST. Hence the prepends below are not optional.

export BT213_PREFIX=/scratch/yuvraj17/bt213
export PATH="$BT213_PREFIX/bin:$PATH"
export LD_LIBRARY_PATH="$BT213_PREFIX/lib:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$BT213_PREFIX/lib/python3.11/site-packages:${PYTHONPATH:-}"
export BABELTRACE_PLUGIN_PATH="$BT213_PREFIX/lib/babeltrace2/plugins"
