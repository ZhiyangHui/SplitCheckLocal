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
    uploadStrong: "Drop, paste (Cmd/Ctrl+V), or click to upload a receipt photo",
    uploadHint: "PNG / JPG / WEBP / HEIC (iPhone) · Auto-deskewed & processed locally",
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
    diff_real_world: "real photo",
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
    deskewedDeg: "Auto-Deskew {deg}°",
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
    resetToAi: "Reset to AI",
    reauditMath: "Re-Audit Math",
    bannerHealedTitle: "Auto-Healed via Multi-View VisionPsy2 + Math Invariant Verification",
    bannerHealedDetTitle: "Auto-Healed via Deterministic Receipt Math Audit",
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
    colDiners: "Assigned Diners (click toggle · dbl-click solo)",
    dinerSoloTitle: "Click to toggle · Double-click to assign exclusively",
    tripLoadTitle: "Click to load this receipt back into editor",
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
    downloadProofPng: "Download Proof + Receipt",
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
    proofReceiptCaption: "Redacted Receipt · Local VisionPsy2",
    copySplitHeader: "SplitCheckLocal Summary - {merchant}",
    copyTripHeader: "SplitCheckLocal Trip Settlement ({count} receipt(s))",
    reconcilePennyNote: "Adjusted {cents} cent(s) for exact reconciliation on: {diners}.",
    reconcileUnbalancedNote:
      "Receipt total differs from sum of items + extras by {delta}; " +
      "review totals before settling.",
    pass2UniqueZh: "",
    pass2FromStripLabel: "(from 3x zoomed strip)",
    copyFallbackError: "Clipboard write blocked by browser; please copy text manually.",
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
    uploadStrong: "拖入、直接粘贴截图（Cmd/Ctrl+V）或点击上传小票",
    uploadHint: "支持 PNG / JPG / WEBP / HEIC（iPhone）· 自动纠偏并 100% 本地离线处理",
    emptyStateHtml:
      "点击上方任意测试样例（推荐试 <strong>样例 03：模糊咖啡渍</strong> 体验 Pass-2 自动自愈，" +
      "或 <strong>样例 04：重度遮挡</strong> 体验安全人工兜底），或直接拖入实拍照片。",
    loadingStateHtml:
      "正在调用本地 <strong>QVAC VisionPsy2-850M</strong> 提取明细并运行数学恒等式核验...",

    diff_standard: "标准",
    diff_moderate: "中等",
    diff_tricky: "困难",
    diff_extreme: "极限",
    diff_real_world: "真实实拍",
    samplePrefix: "样例",
    sample_sample_01_title: "清晰西餐账单（USD）",
    sample_sample_01_desc: "印刷清晰的 4 道菜西餐账单，含消费税与小费。",
    sample_sample_02_title: "港式点心多份 + 10% 服务费 + 折扣（HKD）",
    sample_sample_02_desc: "含多份单价乘法、10% 加一服务费与负号会员折扣。",
    sample_sample_03_title: "模糊倾斜 + 咖啡渍热敏纸（USD）",
    sample_sample_03_desc: "褪色热敏纸、价格列咖啡渍、折痕阴影、轻微倾斜与对焦模糊。",
    sample_sample_04_title: "重度墨污遮挡双行价格（极限兜底，USD）",
    sample_sample_04_desc: "不透明墨迹同时遮盖两行相邻价格，验证系统拒绝瞎猜并交人工核对。",
    sample_sample_05_title: "真实实拍：瑞士餐厅热敏纸（CHF · 含税价）",
    sample_sample_05_desc: "木桌实拍真小票（CC BY-SA 3.0）：主币种 CHF、内含 7.6% 增值税与欧元参考汇率。",
    sample_sample_06_title: "真实实拍：严重揉皱咖啡馆小票（IDR · 折扣）",
    sample_sample_06_desc: "CORD-v2 真实褶皱小票（CC-BY-4.0）：千分位逗号、多份总价自愈与 10% 折扣。",
    sample_sample_07_title: "真实实拍：6 道菜餐厅 + 服务费 + PB1 税（IDR）",
    sample_sample_07_desc: "CORD-v2 手机高清实拍（CC-BY-4.0）：Pass-2 放大价格列自动恢复遗漏税费。",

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
    deskewedDeg: "自动纠偏 {deg}°",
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
    resetToAi: "恢复识别原值",
    reauditMath: "重新核验",
    bannerHealedTitle: "已通过多视角 VisionPsy2 + 数学恒等式自动自愈",
    bannerHealedDetTitle: "已通过确定性收据数学审计自动自愈",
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
    colDiners: "分摊成员（单击切换 · 双击独享）",
    dinerSoloTitle: "单击切换分摊 · 双击设为该成员独享",
    tripLoadTitle: "点击重新载入此小票至编辑区",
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
    downloadProofPng: "下载脱敏小票+分账合图",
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
    proofReceiptCaption: "本地脱敏小票原件 · 零云端上传",
    copySplitHeader: "SplitCheckLocal 分账清单 - {merchant}",
    copyTripHeader: "SplitCheckLocal 多单结账方案（共 {count} 张小票）",
    reconcilePennyNote: "已微调 {cents} 分以精确对平：{diners}。",
    reconcileUnbalancedNote: "菜品及附加费合计与小票总额相差 {delta}，请先核对金额后再结账。",
    pass2UniqueZh:
      "一轮与 3 倍放大价格列存在分歧项：{disputes}。" +
      "在真实视觉读数中仅存在唯一组合同时满足小计（{sub}）与总额（{tot}）恒等式，零数字编造。",
    pass2FromStripLabel: "（来自 3 倍放大价格列）",
    pass2FromFooterLabel: "（来自 3 倍放大底部税费）",
    pass2ExtPriceLabel: "（打印价已含数量，非单价）",
    pass2TaxInclLabel: "（已内含于总价，免重复加税）",
    pass2HealedRowZh: "已由 Pass 1 ({oldVal}) 自动修正为 Pass 2 放大重读 ({newVal})（通过数学恒等式验证）",
    pass2ExtRowZh: "已自动修正多份行总价：{oldVal} -> {newVal}（打印价格已包含数量）",
    pass2ViewsConfirmedZh: "一轮全图与 3 倍放大价格列读数完全一致，并通过全部数学恒等式校验。",
    pass2TaxInclDetailZh:
      "小票印出的税额（{tax}）已包含在菜价与应付总额（{tot}）中；已将额外加税清零防止重复收费。",
    pass2QtyDetailZh: "通过收据数学恒等式自动消除了多份菜品行总价误乘数量的歧义。",
    pass2FooterTaxZh:
      "菜品明细已匹配小计，3 倍放大价格列在底部实测读回遗漏税费（{tax}），补齐总额（{tot}）。",
    pass2NoMatchZh: "已交叉检验 {combos} 种真实视觉读数组合，均未在误差范围内满足数学恒等式。",
    pass2ShadowFailZh: "去阴影全图兜底重读仍未通过数学核验，已拒绝盲猜并交由人工确认。",
    pass2AmbiguousZh: "检测到 {count} 组同时满足数学恒等式的候选组合，拒绝盲猜并交由人工确认。",
    pass2ShadowAdoptedZh: "去阴影全图兜底重读已通过全部确定性数学恒等式校验。",
    pass2ChargesPairZh:
      "3 倍放大价格列在底部实测读回遗漏的服务费（{svc}）与税费（{tax}），补齐总额（{tot}）。",
    pass2PhantomSubZh:
      "一轮与 3 倍放大价格列全部菜品一致且匹配应付总额（{tot}），已自动修正未印出的偏差小计（{oldSub}）。",
    pass2RevertedTaxAddZh:
      "一轮总额（{oldTot}）并未印在纸面上；3 倍放大价格列证实原含税应付总额为（{sub}），" +
      "已撤销重复叠加的 {tax} 税费。",
    pass2CorrectedTaxZh:
      "3 倍放大底部价格列修正了误读税额（{oldTax} → {newTax}），与应付总额（{tot}）精确一致。",
    pass2DerivedUnitZh: "已按多份行总价自动反算单价，消除一轮将行总价误抄入单价的冲突。",
    pass2Rescaled1000xZh:
      "3 倍放大价格列确认整单采用 3 位千分位计数法，已自动将一轮缩水金额还原 1000 倍。",
    pass2NotPrintedLabel: "（小票未印小计行）",
    pass2RevertedAddLabel: "（撤销未印出的重复加税）",
    pass2PreTaxSumLabel: "（税前菜品合计）",
    pass2Scale1000xLabel: "（3 倍放大条确认千分位 1000×）",
    visualNoteBlurred: "局部模糊/遮挡",
    visualNoteFaded: "字迹褪色",
    visualNoteStained: "存在污渍干扰",
    issueSubtotalMismatch: "菜品小计合计（{obs}）与小票印出小计（{exp}）不一致，差额 {delta}。",
    issueGrandTotalMismatch: "核算应付总额（{obs}）与小票印出总额（{exp}）不一致，差额 {delta}。",
    issueLowConfidence: "「{item}」视觉置信度较低（{note}），建议核对金额。",
    issueBlurryImage: "VisionPsy2 检测到小票存在模糊、褪色或局部遮挡。",
    issueNoItems: "未能从小票中识别出有效菜品行。",
    issueMissingTotal: "未能从小票中读取到应付总额。",
    issueNegPrice: "存在负数菜品金额，请检查该行录入。",
    issueLineMult: "数量 × 单价与行金额不符，差额 {delta}。",
    hintSingleDigitZh:
      "请核对「{item}」：疑似单字 {oldCh}→{newCh} 误读（{orig} → {cand}），可正好消除 {delta} 差额。",
    copyFallbackError: "浏览器禁止自动写入剪贴板，请手动复制。",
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

/**
 * Format a localized reconciliation or bill-mismatch note from SplitResponse metadata.
 * @param {"en"|"zh"} lang Active locale code.
 * @param {Object} splitData SplitResponse object returned by /api/split.
 * @returns {string|null} Localized note, or null when shares already match exactly.
 */
export function formatReconcileNote(lang, splitData) {
  if (!splitData) {
    return null;
  }
  const gap = Number(splitData.unbalanced_delta || 0);
  if (Math.abs(gap) > 0.001) {
    const sign = gap > 0 ? "+" : "";
    return t(lang, "reconcileUnbalancedNote", { delta: `${sign}${gap.toFixed(2)}` });
  }
  const cents = Number(splitData.penny_adjustment_cents || 0);
  const diners = splitData.penny_adjustment_diners || [];
  if (cents !== 0 && diners.length > 0) {
    const sign = cents > 0 ? "+" : "";
    const sep = lang === "zh" ? "、" : ", ";
    return t(lang, "reconcilePennyNote", {
      cents: `${sign}${cents}`,
      diners: diners.join(sep),
    });
  }
  return splitData.penny_adjustment_note || null;
}

/**
 * Localize backend self-heal details, diff fields, and visual notes for the active locale.
 * @param {"en"|"zh"} lang Active locale code.
 * @param {string} raw Backend-authored English message or note.
 * @returns {string} Localized text in Chinese mode, or original English text.
 */
export function localizeBackendText(lang, raw) {
  if (lang !== "zh" || !raw) {
    return raw || "";
  }
  const healedRowMatch = raw.match(
    /Auto-corrected from Pass-1 ([\d.]+) -> Pass-2 zoomed crop ([\d.]+)/
  );
  if (healedRowMatch) {
    return t(lang, "pass2HealedRowZh", {
      oldVal: healedRowMatch[1],
      newVal: healedRowMatch[2],
    });
  }
  const extRowMatch = raw.match(/Auto-corrected extended line price: ([\d.]+) -> ([\d.]+)/);
  if (extRowMatch) {
    return t(lang, "pass2ExtRowZh", { oldVal: extRowMatch[1], newVal: extRowMatch[2] });
  }
  const uniqueRegex = new RegExp(
    "Disputed readings between .*?: (.+?)\\. Exactly 1 combination satisfied " +
      ".*?subtotal \\(([\\d.]+)\\).*?grand total \\(([\\d.]+)\\)"
  );
  const uniqueMatch = raw.match(uniqueRegex);
  if (uniqueMatch) {
    return t(lang, "pass2UniqueZh", {
      disputes: uniqueMatch[1],
      sub: uniqueMatch[2],
      tot: uniqueMatch[3],
    });
  }
  const taxInclMatch = raw.match(
    /Printed tax \(([\d.]+)\) is already included inside item prices and grand total \(([\d.]+)\)/
  );
  if (taxInclMatch) {
    return t(lang, "pass2TaxInclDetailZh", { tax: taxInclMatch[1], tot: taxInclMatch[2] });
  }
  if (raw.includes("Resolved multi-quantity extended-price ambiguity")) {
    return t(lang, "pass2QtyDetailZh");
  }
  const footerTaxMatch = raw.match(
    /observed footer tax \(([\d.]+)\) completing grand total \(([\d.]+)\)/
  );
  if (footerTaxMatch) {
    return t(lang, "pass2FooterTaxZh", { tax: footerTaxMatch[1], tot: footerTaxMatch[2] });
  }
  if (raw.includes("agreed on every price and satisfied all math invariants")) {
    return t(lang, "pass2ViewsConfirmedZh");
  }
  const noMatch = raw.match(/Tested (\d+) combinations; none matched/);
  if (noMatch) {
    return t(lang, "pass2NoMatchZh", { combos: noMatch[1] });
  }
  const ambigMatch = raw.match(/Found (\d+) valid combinations across disputed views/);
  if (ambigMatch) {
    return t(lang, "pass2AmbiguousZh", { count: ambigMatch[1] });
  }
  if (raw.includes("Shadow-normalized fallback also failed math")) {
    return t(lang, "pass2ShadowFailZh");
  }
  if (raw.includes("Shadow-normalized full re-read passed every deterministic math")) {
    return t(lang, "pass2ShadowAdoptedZh");
  }
  const pairMatch = raw.match(
    /observed omitted service \(([\d.]+)\) and tax \(([\d.]+)\) completing grand total \(([\d.]+)\)/
  );
  if (pairMatch) {
    return t(lang, "pass2ChargesPairZh", {
      svc: pairMatch[1],
      tax: pairMatch[2],
      tot: pairMatch[3],
    });
  }
  const phantomSubMatch = raw.match(
    /matched Total \(([\d.]+)\); replaced unprinted Pass-1 subtotal \(([\d.]+)\)/
  );
  if (phantomSubMatch) {
    return t(lang, "pass2PhantomSubZh", {
      tot: phantomSubMatch[1],
      oldSub: phantomSubMatch[2],
    });
  }
  const revertedTaxMatch = raw.match(
    /Pass-1 Total \(([\d.]+)\) was NOT printed.*?Total \(([\d.]+)\) with ([\d.]+)/
  );
  if (revertedTaxMatch) {
    return t(lang, "pass2RevertedTaxAddZh", {
      oldTot: revertedTaxMatch[1],
      sub: revertedTaxMatch[2],
      tax: revertedTaxMatch[3],
    });
  }
  const corrTaxMatch = raw.match(
    /corrected misread tax \(([\d.]+) -> ([\d.]+)\) to match grand total \(([\d.]+)\)/
  );
  if (corrTaxMatch) {
    return t(lang, "pass2CorrectedTaxZh", {
      oldTax: corrTaxMatch[1],
      newTax: corrTaxMatch[2],
      tot: corrTaxMatch[3],
    });
  }
  if (raw.includes("Derived per-unit price from extended line total")) {
    return t(lang, "pass2DerivedUnitZh");
  }
  if (raw.includes("rescaled Pass-1 amounts by 1000x")) {
    return t(lang, "pass2Rescaled1000xZh");
  }
  const lower = raw.trim().toLowerCase();
  if (["blurry", "blurred", "obscured", "ink blot", "partially obscured"].includes(lower)) {
    return t(lang, "visualNoteBlurred");
  }
  if (lower === "faded") {
    return t(lang, "visualNoteFaded");
  }
  if (lower === "stained") {
    return t(lang, "visualNoteStained");
  }
  return raw
    .replace(/^service_charge:\s*/i, "服务费：")
    .replace(/^tax:\s*/i, "税费：")
    .replace(/^subtotal:\s*/i, "小计：")
    .replace(/^total:\s*/i, "总额：")
    .replace(/^discount:\s*/i, "折扣：")
    .replaceAll("(from 3x zoomed strip)", t(lang, "pass2FromStripLabel"))
    .replaceAll("(from 3x zoomed footer)", t(lang, "pass2FromFooterLabel"))
    .replaceAll("(extended price, not unit)", t(lang, "pass2ExtPriceLabel"))
    .replaceAll("(already included in Total)", t(lang, "pass2TaxInclLabel"))
    .replaceAll("(not printed on receipt)", t(lang, "pass2NotPrintedLabel"))
    .replaceAll("(reverted unprinted addition)", t(lang, "pass2RevertedAddLabel"))
    .replaceAll("(pre-tax item sum)", t(lang, "pass2PreTaxSumLabel"))
    .replaceAll("(1000x thousands scale from 3x strip)", t(lang, "pass2Scale1000xLabel"));
}

/**
 * Localize a structured AuditIssue returned by /api/audit using its machine code.
 * @param {"en"|"zh"} lang Active locale code.
 * @param {Object} issue AuditIssue object with code, message, expected/observed/delta.
 * @returns {string} Localized human-readable audit explanation.
 */
export function localizeAuditIssue(lang, issue) {
  if (lang !== "zh" || !issue) {
    return issue?.message || "";
  }
  const fmt = (n) => (n != null ? Number(n).toFixed(2) : "N/A");
  const fmtDelta = (d) => (d != null ? `${d >= 0 ? "+" : ""}${Number(d).toFixed(2)}` : "0.00");

  switch (issue.code) {
    case "SUBTOTAL_MISMATCH":
      return t(lang, "issueSubtotalMismatch", {
        obs: fmt(issue.observed_value),
        exp: fmt(issue.expected_value),
        delta: fmtDelta(issue.delta),
      });
    case "GRAND_TOTAL_MISMATCH":
      return t(lang, "issueGrandTotalMismatch", {
        obs: fmt(issue.observed_value),
        exp: fmt(issue.expected_value),
        delta: fmtDelta(issue.delta),
      });
    case "BLURRY_OR_DAMAGED_IMAGE":
      return t(lang, "issueBlurryImage");
    case "NO_ITEMS_EXTRACTED":
      return t(lang, "issueNoItems");
    case "MISSING_GRAND_TOTAL":
      return t(lang, "issueMissingTotal");
    case "NEGATIVE_LINE_PRICE":
      return t(lang, "issueNegPrice");
    case "LINE_MULTIPLICATION_MISMATCH":
      return t(lang, "issueLineMult", { delta: fmtDelta(issue.delta) });
    case "LOW_VISUAL_CONFIDENCE": {
      const m = (issue.message || "").match(/on '(.+?)' \((.+?)\)/);
      if (m) {
        return t(lang, "issueLowConfidence", {
          item: m[1],
          note: localizeBackendText(lang, m[2]),
        });
      }
      return issue.message;
    }
    default:
      return issue.message;
  }
}

/**
 * Localize a single-digit OCR confusion hint returned by /api/audit.
 * @param {"en"|"zh"} lang Active locale code.
 * @param {string} hint Raw English hint string.
 * @returns {string} Localized hint string.
 */
export function localizeDiscrepancyHint(lang, hint) {
  if (lang !== "zh" || !hint) {
    return hint || "";
  }
  const m = hint.match(
    /Check '(.+?)': single-digit (\d)->(\d) confusion \(([\d.]+) -> ([\d.]+)\) .*? ([+-][\d.]+) gap/
  );
  if (!m) {
    return hint;
  }
  return t(lang, "hintSingleDigitZh", {
    item: m[1],
    oldCh: m[2],
    newCh: m[3],
    orig: m[4],
    cand: m[5],
    delta: m[6],
  });
}
