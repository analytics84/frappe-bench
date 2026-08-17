#!/bin/bash

echo ""
echo "=================================================="
echo "1. EXISTING OPTIBLACK / CRM LOGOS"
echo "=================================================="

find apps \
  -type f \
  \( -iname "*.svg" -o -iname "*.png" -o -iname "*.webp" -o -iname "*.ico" \) \
  2>/dev/null \
  | grep -Ei "optiblack|logo|brand|favicon" \
  | sort

echo ""
echo "=================================================="
echo "2. LOGO REFERENCES IN CRM"
echo "=================================================="

grep -R -nEi \
  "optiblack|logo|favicon|splash|loading" \
  apps/crm \
  --include="*.js" \
  --include="*.ts" \
  --include="*.tsx" \
  --include="*.vue" \
  --include="*.html" \
  --include="*.css" \
  --include="*.scss" \
  --include="*.json" \
  2>/dev/null \
  | head -200

echo ""
echo "=================================================="
echo "3. FRAPPE LOADING / SPLASH FILES"
echo "=================================================="

grep -R -nEi \
  "splash|loading-logo|loading.*frappe|frappe.*logo|app-logo|boot-logo" \
  apps/frappe/frappe \
  --include="*.html" \
  --include="*.js" \
  --include="*.ts" \
  --include="*.vue" \
  --include="*.css" \
  --include="*.scss" \
  2>/dev/null \
  | head -200

echo ""
echo "=================================================="
echo "4. WHATSAPP APP LOGO CONFIGURATION"
echo "=================================================="

grep -nEi \
  "app_logo|logo|favicon|brand_html|add_to_apps_screen|app_include_js|app_include_css" \
  apps/whatsapp_inbox/whatsapp_inbox/hooks.py \
  2>/dev/null

echo ""
echo "=================================================="
echo "5. CHECK CONFIGURED WHATSAPP LOGO FILES"
echo "=================================================="

find \
  apps/whatsapp_inbox/whatsapp_inbox/public \
  sites/assets/whatsapp_inbox \
  -type f \
  \( -iname "*.svg" -o -iname "*.png" -o -iname "*.webp" \) \
  2>/dev/null \
  | sort

echo ""
echo "=================================================="
echo "6. APPS PAGE SOURCE / LOGO REFERENCES"
echo "=================================================="

grep -R -nEi \
  "Select an app to continue|add_to_apps_screen|apps-page|apps page" \
  apps/frappe \
  --include="*.html" \
  --include="*.js" \
  --include="*.ts" \
  --include="*.vue" \
  2>/dev/null \
  | head -120

echo ""
echo "=================================================="
echo "INSPECTION COMPLETE — NO FILES CHANGED"
echo "=================================================="
