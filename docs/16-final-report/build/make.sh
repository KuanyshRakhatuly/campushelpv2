set -e
python3 build.py dummy.json >/dev/null
soffice --headless --convert-to pdf CampusHelp_qorytyndy_esep.docx >/dev/null 2>&1
python3 pages.py CampusHelp_qorytyndy_esep.pdf >/dev/null
python3 build.py pages.json
soffice --headless --convert-to pdf CampusHelp_qorytyndy_esep.docx >/dev/null 2>&1
cp pages.json pages1.json; python3 pages.py CampusHelp_qorytyndy_esep.pdf >/dev/null
cmp -s pages1.json pages.json && echo STABLE || echo UNSTABLE
pdfinfo CampusHelp_qorytyndy_esep.pdf | grep Pages; pdffonts CampusHelp_qorytyndy_esep.pdf | awk 'NR>2{print $1}' | sed 's/.*+//' | sort -u | tr '\n' ' '
