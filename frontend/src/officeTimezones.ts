const timezones = [
  ['Europe/Kaliningrad', ['Калининград']],
  ['Europe/Moscow', ['Москва', 'Санкт-Петербург', 'Казань', 'Нижний Новгород', 'Краснодар', 'Ростов-на-Дону', 'Сочи']],
  ['Europe/Samara', ['Самара', 'Тольятти', 'Ижевск']],
  ['Europe/Saratov', ['Саратов']],
  ['Asia/Yekaterinburg', ['Екатеринбург', 'Челябинск', 'Тюмень', 'Пермь', 'Уфа']],
  ['Asia/Omsk', ['Омск']],
  ['Asia/Novosibirsk', ['Новосибирск']],
  ['Asia/Krasnoyarsk', ['Красноярск', 'Абакан', 'Норильск']],
  ['Asia/Irkutsk', ['Иркутск', 'Улан-Удэ']],
  ['Asia/Yakutsk', ['Якутск', 'Благовещенск']],
  ['Asia/Chita', ['Чита']],
  ['Asia/Vladivostok', ['Владивосток', 'Хабаровск']],
  ['Asia/Magadan', ['Магадан']],
  ['Asia/Sakhalin', ['Южно-Сахалинск']],
  ['Asia/Kamchatka', ['Петропавловск-Камчатский']],
  ['Asia/Anadyr', ['Анадырь']],
] as const;

export const officeTimezoneOptions = timezones.map(([value, cities]) => ({ value, label: cities.join(', ') }));

export function timezoneForOfficeCity(city: string) {
  const name = city.trim().toLocaleLowerCase('ru').replace(/^г\.\s*/, '');
  return timezones.find(([, cities]) => cities.some((entry) => entry.toLocaleLowerCase('ru') === name))?.[0];
}
