export const categories = {
  hospital: { label: 'Krankenhäuser', singular: 'Krankenhaus', description: 'Erfasste Krankenhausstandorte. Kein Nachweis einer allgemeinen Akut- oder Notfallversorgung.', icon: 'hospital' },
  gp: { label: 'Hausarztpraxen', singular: 'Hausarztpraxis', description: 'Standorte mit ausdrücklich erfasster allgemeinmedizinischer Fachrichtung.', icon: 'cross' },
  pediatric: { label: 'Kinderarztpraxen', singular: 'Kinderarztpraxis', description: 'Standorte mit ausdrücklich erfasster kinderärztlicher Fachrichtung.', icon: 'child' },
};

export const formatNumber = n => new Intl.NumberFormat('de-DE').format(n);
export const formatTime = minutes => minutes < 60 ? `${Math.round(minutes)} Min.` : `${Math.floor(minutes / 60)} Std. ${Math.round(minutes % 60)} Min.`;
export const formatDistance = metres => Math.round(metres) < 1000 ? `${formatNumber(Math.round(metres))} m` : `${new Intl.NumberFormat('de-DE', { maximumFractionDigits: 1 }).format(metres / 1000)} km`;

export function legendBins(breaks) {
  return [...breaks, Infinity].map((max, index) => ({
    number: index + 1,
    label: index === 0 ? `< ${formatNumber(max)}` : Number.isFinite(max) ? `${formatNumber(breaks[index - 1])} - <${formatNumber(max)}` : `ab ${formatNumber(breaks[index - 1])}`,
  }));
}

export function swatchTextColor(color) {
  const rgb = color.match(/[a-f\d]{2}/gi).map(value => parseInt(value, 16) / 255);
  const linear = rgb.map(value => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4);
  const y = linear[0] * .2126 + linear[1] * .7152 + linear[2] * .0722;
  return 1.05 / (y + .05) >= (y + .05) / .05 ? '#ffffff' : '#000000';
}

export function configureCategories(specs) {
  for (const key of Object.keys(categories)) delete categories[key];
  Object.assign(categories, specs);
}
