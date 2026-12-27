/**
 * Bilingual UI localization dictionary (English default + Simplified Chinese toggle).
 * Only the `zh` translation values contain Simplified Chinese UI copy as explicitly
 * requested by the user; all keys, comments, and default strings remain pure English.
 */

const STORAGE_KEY_LANG = "splitcheck_lang_v1";

export const TRANSLATIONS = {
  en: {
    brandSubtitle: "Privacy-First Local Receipt Auditor & Group Splitter · QVAC VisionPsy2-850M",
    healthChecking: "Checking local VisionPsy2...",
    healthReady: "VisionPsy2-850M Local Ready",
    healthOffline: "VisionPsy2 Server Offline (port 8081)",
    healthUnreachable: "Backend Unreachable",
    offlineBadge: "100% Offline · Zero Cloud Uploads",
    localInference: "Local Inference",
    langToggleLabel: "简体中文",

    sec1Title: "1. Load a Sample Receipt or Upload Your Own Photo",
    sec1Subtitle: "All inference runs locally via QVAC VisionPsy2-850M",
    uploadStrong: "Drop a receipt photo here or click to upload",
    uploadHint: "PNG / JPG / WEBP / HEIC (iPhone) · Processed locally on your device",
    emptyStateHtml:
      "Select any bundled benchmark receipt above (try <strong>Sample 03: Blurry &amp; " +
      "Stained</strong> for Pass-2 self-healing, or <strong>Sample 04: Torn &amp; " +
      "Obscured</strong> for safe human fallback) or upload your own.",
    loadingStateHtml:
      "Running local <strong>QVAC VisionPsy2-850M</strong> extraction + deterministic " +
      "math-invariant audit...",

    diff_standard: "standard",
    diff_moderate: "moderate",
    diff_tricky: "tricky",
    diff_extreme: "extreme",
    samplePrefix: "Sample",

    sec2Title: "2. Receipt Vision & Model Trace",
    imageLabel: "Image",
    quality_clear: "clear",
    quality_moderate: "moderate",
    quality_blurry_or_damaged: "blurry/damaged",
    blurFooter: "Blur Footer",
    showOriginal: "Show Original",
    saveSafeReceipt: "Save Safe Receipt",
    rotateRescan: "Rotate 90° & Re-Scan",
    exifUpright: "EXIF Upright",
    rotatedDeg: "Rotated {deg}°",
    deskTrimmed: "Desk Trimmed",
    resized: "Resized",
    privacyShieldTitle: "Local Privacy Shield:",
    privacyShieldBody:
      "Potential sensitive tokens detected ({fields}). Click Blur Footer or " +
      "Save Safe Receipt before sharing in group chat.",
    pass2Heading: "Auto-Triggered Pass 2: 3x Zoomed & Sharpened Price Strip",
    pass1RawLabel: "Pass 1 Raw:",
    pass2FinalLabel: "Pass 2 Final:",
    auditPassShort: "Audit PASS",
    auditFailShort: "Audit FAIL",
    needsReviewShort: "Needs Review",
    inspectRawSummary: "Inspect Raw VisionPsy2-850M Outputs & Prompts",

    sec3Title: "3. Deterministic Math Audit & Line-Item Verification",
    addItem: "+ Add Item",
    reauditMath: "Re-Audit Math",
    bannerHealedTitle: "Auto-Healed via Multi-View VisionPsy2 + Math Invariant Verification",
    bannerHealedSub:
      "Pass 1 failed subtotal check (diff {delta}). Pass 2 re-read the 3x zoomed " +
      "price strip locally and resolved the unique math-verified receipt.",
    bannerPassTitle: "Math-Invariant Audit Passed - Ready to Split",
    bannerWarnTitle: "Human Verification Needed Before Finalizing Split",
    likelyFixHint: "Likely OCR Fix Hint:",
    dinersLabel: "DINERS:",
    addDinerPlaceholder: "Add diner...",
    addDinerBtn: "+ Add",
    colItem: "Item",
    colQty: "Qty",
    colPrice: "Line Price",
    colDiners: "Assigned Diners (click to toggle)",
    allDiners: "All",
    badgeFixed: "Pass-2 Fixed",
    badgeLow: "Low Conf",
    badgeMed: "Check",
    manualItemName: "New Item",
    manualItemNote: "Added manually",
    humanVerifiedNote: "Human-verified inline",
    removeStrayTitle: "Remove stray item",

    lblSubtotal: "Subtotal",
    lblTax: "Tax",
    lblService: "Service Charge",
    lblTip: "Tip",
    lblDiscount: "Discount (-)",
    lblTotal: "Grand Total",
    quickTipLabel: "QUICK TIP (% OF SUBTOTAL):",

    sec4Title: "4. Penny-Exact Group Split",
    paidByLabel: "Paid By:",
    extrasProportional: "Extras: Proportional",
    extrasEqual: "Extras: Equal",
    addToTrip: "+ Add to Trip Ledger",
    copySummary: "Copy Summary",
    copied: "Copied",
    downloadPng: "Download PNG Card",
    exportCsv: "Export CSV",
    reconciledSum: "Reconciled Sum:",
    grandTotalLabel: "Grand Total:",
    exactPennyMatch: "Exact penny match",
    shareMetaItems: "Items",
    shareMetaTax: "Tax",
    shareMetaSvc: "Svc",
    shareMetaTip: "Tip",
    shareMetaDisc: "Disc",

    sec5Title: "5. Multi-Receipt Trip Ledger & Who-Pays-Whom Settlement",
    copySettlement: "Copy Settlement",
    clearLedger: "Clear Ledger",
    paidByInline: "Paid by",
    ledgerMeta: "{currency} Ledger · {count} receipt(s) · Total {currency} {total}",
    allSettled: "All balances are settled.",
    paysVerb: "pays",
    analysisFailed: "Analysis failed:",

    cardSubtitle: "SplitCheckLocal · 100% Local QVAC VisionPsy2-850M",
    cardVerified: "MATH VERIFIED",
    cardReview: "REVIEW FLAGGED",
    cardTotalBar: "GRAND TOTAL (RECONCILED)",
    copySplitHeader: "SplitCheckLocal Summary - {merchant}",
    copyTripHeader: "SplitCheckLocal Trip Settlement ({count} receipt(s))",
  },

  zh: {
    brandSubtitle: "本地隐私优先小票核验与聚餐分账助手 · 基于 QVAC VisionPsy2-850M",
    healthChecking: "正在检测本地 VisionPsy2 服务...",
    healthReady: "本地 VisionPsy2-850M 就绪",
    healthOffline: "本地 VisionPsy2 未启动（端口 8081）",
    healthUnreachable: "后端服务不可达",
    offlineBadge: "100% 离线 · 零云端上传",
    localInference: "本地推理",
    langToggleLabel: "English",

    sec1Title: "1. 加载测试样例或上传你的实拍小票",
    sec1Subtitle: "全部视觉识别均在本地由 QVAC VisionPsy2-850M 完成",
    uploadStrong: "拖入小票照片或点击选择上传",
    uploadHint: "支持 PNG / JPG / WEBP / HEIC（iPhone 原图）· 仅在本机离线处理",
    emptyStateHtml:
      "点击上方任意测试样例（推荐试 <strong>样例 03：模糊咖啡渍</strong> 体验 Pass-2 自动自愈，" +
      "或 <strong>样例 04：重度遮挡</strong> 体验安全人工兜底），或直接拖入实拍照片。",
    loadingStateHtml:
      "正在调用本地 <strong>QVAC VisionPsy2-850M</strong> 提取明细并运行数学恒等式核验...",

    diff_standard: "标准",
    diff_moderate: "中等",
    diff_tricky: "困难",
    diff_extreme: "极限",
    samplePrefix: "样例",

    sec2Title: "2. 小票视觉预览与模型追踪",
    imageLabel: "画质",
    quality_clear: "清晰",
    quality_moderate: "一般",
    quality_blurry_or_damaged: "模糊/污损",
    blurFooter: "底部打码",
    showOriginal: "显示原图",
    saveSafeReceipt: "保存脱敏小票",
    rotateRescan: "旋转 90° 重扫",
    exifUpright: "EXIF 自动扶正",
    rotatedDeg: "旋转 {deg}°",
    deskTrimmed: "已裁桌边",
    resized: "已缩放",
    privacyShieldTitle: "本地隐私护盾：",
    privacyShieldBody:
      "检测到可能的敏感支付/个人字段（{fields}）。发群对账前建议点击「底部打码」" +
      "或「保存脱敏小票」。",
    pass2Heading: "自动触发 Pass 2：价格列 3 倍放大锐化重读",
    pass1RawLabel: "Pass 1 原始：",
    pass2FinalLabel: "Pass 2 最终：",
    auditPassShort: "核验通过",
    auditFailShort: "核验异常",
    needsReviewShort: "需人工核对",
    inspectRawSummary: "查看 VisionPsy2-850M 原始输出与提示词",

    sec3Title: "3. 确定性数学自检与菜品明细核对",
    addItem: "+ 添加菜品",
    reauditMath: "重新核验",
    bannerHealedTitle: "已通过多视角 VisionPsy2 + 数学恒等式自动自愈",
    bannerHealedSub:
      "Pass 1 小计核验未通过（差额 {delta}）。Pass 2 本地重读 3 倍放大价格列，" +
      "唯一锁定满足数学恒等式的精确结果。",
    bannerPassTitle: "数学恒等式核验通过 — 可直接分账",
    bannerWarnTitle: "发现异常或低置信度项 — 请先人工核对再分账",
    likelyFixHint: "疑似单字模糊纠错提示：",
    dinersLabel: "参餐成员：",
    addDinerPlaceholder: "输入成员名...",
    addDinerBtn: "+ 添加",
    colItem: "菜品名称",
    colQty: "数量",
    colPrice: "金额",
    colDiners: "分摊成员（点击切换）",
    allDiners: "全员",
    badgeFixed: "二轮自愈",
    badgeLow: "低置信度",
    badgeMed: "待核对",
    manualItemName: "新增菜品",
    manualItemNote: "手动添加",
    humanVerifiedNote: "已人工行内确认",
    removeStrayTitle: "删除此行",

    lblSubtotal: "小计",
    lblTax: "税费",
    lblService: "服务费",
    lblTip: "小费",
    lblDiscount: "折扣 (-)",
    lblTotal: "应付总额",
    quickTipLabel: "快捷小费（按小计比例）：",

    sec4Title: "4. 精确到分的多人 AA 分账",
    paidByLabel: "垫付人：",
    extrasProportional: "税费/小费：按消费占比",
    extrasEqual: "税费/小费：全员均摊",
    addToTrip: "+ 加入多单账本",
    copySummary: "复制分账文本",
    copied: "已复制",
    downloadPng: "下载分账图片",
    exportCsv: "导出 CSV",
    reconciledSum: "分摊合计：",
    grandTotalLabel: "小票总额：",
    exactPennyMatch: "精确到分零误差",
    shareMetaItems: "菜品",
    shareMetaTax: "税费",
    shareMetaSvc: "服务费",
    shareMetaTip: "小费",
    shareMetaDisc: "折扣",

    sec5Title: "5. 多小票聚会账本与最小转账结账",
    copySettlement: "复制结账方案",
    clearLedger: "清空账本",
    paidByInline: "垫付：",
    ledgerMeta: "{currency} 账本 · 共 {count} 张小票 · 总计 {currency} {total}",
    allSettled: "全员账目已结清，无需转账。",
    paysVerb: "转给",
    analysisFailed: "解析失败：",

    cardSubtitle: "SplitCheckLocal · 100% 本地 QVAC VisionPsy2-850M",
    cardVerified: "数学核验通过",
    cardReview: "需人工核对",
    cardTotalBar: "小票应付总额（精确对平）",
    copySplitHeader: "SplitCheckLocal 分账清单 - {merchant}",
    copyTripHeader: "SplitCheckLocal 多单结账方案（共 {count} 张小票）",
  },
};

/**
 * Load persisted UI language preference from localStorage (defaults to "en").
 * @returns {"en"|"zh"} Active locale code.
 */
export function getInitialLang() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY_LANG);
    return saved === "zh" ? "zh" : "en";
  } catch {
    return "en";
  }
}

/**
 * Persist the selected UI language code in localStorage.
 * @param {"en"|"zh"} lang Selected locale code.
 */
export function saveLang(lang) {
  try {
    localStorage.setItem(STORAGE_KEY_LANG, lang);
  } catch {
    // Ignore private-mode storage errors
  }
}

/**
 * Translate a dictionary key with optional `{placeholder}` interpolation.
 * @param {"en"|"zh"} lang Active locale code.
 * @param {string} key Key inside TRANSLATIONS.
 * @param {Object<string, string|number>} [vars={}] Placeholder substitutions.
 * @returns {string} Localized string.
 */
export function t(lang, key, vars = {}) {
  const dict = TRANSLATIONS[lang] || TRANSLATIONS.en;
  let text = dict[key] ?? TRANSLATIONS.en[key] ?? key;
  Object.entries(vars).forEach(([k, v]) => {
    text = text.replaceAll(`{${k}}`, String(v));
  });
  return text;
}
