// Short plain-language explanations for trade terms, shown behind a small (?) button.

export const glossary = {
  grade:
    'Shops sort used devices into grades. A = like new, B = good with small marks, C = fair with clear damage or a fault, D = poor or for parts. A lower grade means a lower offer. Your grade is set by the most serious problem found.',
  level:
    'How bad one problem is, from 0 (none) to 4 (severe). The same scale is used by the AI and by you, so a "2" always means the same thing.',
  buyback_offer: 'The price a shop says it will pay you for the device. The final offer is set after the shop checks it.',
  asking_price: 'The price shops sell a similar used device for. You will usually get less when you sell, because the shop adds its margin.',
  completed_sale: 'A price a similar device really sold for.',
  deduction: 'Money a shop takes off its best price for one defect, for example a cracked screen or a weak battery.',
  net: 'What you keep after paying for any repair: sale price minus repair cost. Selling fees are not included.',
  avoided_cost: 'Not cash: the money you do not spend on buying a similar used device because you keep this one.',
  estimate:
    'Solid = based on real offers and complete checks. Rough = some information is missing (for example an unknown check or only shop selling prices), so the real amount may differ. Not enough data = no usable local prices.',
  match: 'How closely the price matches your device: exact = same model and storage, close = small differences, indicative = a similar model, shown but not used.',
} as const

export type GlossaryKey = keyof typeof glossary
