set -e
cd /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe
python3 -I fetch_zones.py . ../juris.json > fz.log 2>&1
python3 -I merge_zones.py > mz.log 2>&1
bash rebuild.sh
cp mapdata/* /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/site/data/
cd /home/user/nj-ios-tracker
python3 -I /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/pagesify.py /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/site/index.html map/index.html
cp /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/site/data/* map/data/; cp /mnt/project-files/zoning/nj_ios_zones.csv data/; cp /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/nj_ios_parcels.csv /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/zone_match_report.csv data/; cp /mnt/project-files/map/nj_ios_parcels.xlsx data/; cp /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/*.py /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/*.sh pipeline/; cp /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/zone_match_report.csv /mnt/project-files/map/
git add -A
git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -q -m "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_0115nbyutvXggysvsrR9ozGa"
for i in 1 2 3 4; do git -c push.negotiate=true push -q origin main && break; sleep $((i*3)); done
head -9 /tmp/claude-0/-home-user/29fe75cc-91a0-58d2-b91b-cdea3d9093b7/scratchpad/pipe/build.log
echo FULL_OK
