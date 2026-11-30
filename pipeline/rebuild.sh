set -e
python3 -I fetch_parcels2.py > fp2.log 2>&1
python3 -I fetch_extra.py > fx.log 2>&1
python3 -I build.py > build.log 2>&1
python3 -I write_xlsx.py > xl.log 2>&1
echo REBUILD_OK
