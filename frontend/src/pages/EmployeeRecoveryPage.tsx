import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { api, getApiErrorMessage, getCsrfToken } from '../api';
import { rememberedEmployeeCard } from '../employeeLogin';

export default function EmployeeRecoveryPage({ reset = false }: { reset?: boolean }) {
  const [card, setCard] = useState(rememberedEmployeeCard);
  const [link] = useState(() => {
    const params = new URLSearchParams(window.location.hash.slice(1));
    return { uid: params.get('uid') ?? '', token: params.get('token') ?? '' };
  });
  const [consentDocument, setConsentDocument] = useState<string | null>(null);
  const [ready, setReady] = useState(!reset);
  const [consent, setConsent] = useState(false);
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!reset) return;
    if (!link.uid || !link.token) {
      setError('Ссылка недействительна. Запросите новое письмо.');
      return;
    }

    let active = true;
    getCsrfToken()
      .then(() => api.post<{ consent_document: string | null }>('/auth/employee/password-reset/preview/', link))
      .then(({ data }) => {
        if (!active) return;
        setConsentDocument(data.consent_document);
        setReady(true);
      })
      .catch((failure) => {
        if (active) setError(getApiErrorMessage(failure, 'Не удалось проверить ссылку.'));
      });
    return () => { active = false; };
  }, [link, reset]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await getCsrfToken();
      const { data } = reset
        ? await api.post<{ detail: string }>('/auth/employee/password-reset/confirm/', {
            ...link, new_password: password, new_password_confirm: confirmation, privacy_consent: consent,
          })
        : await api.post<{ detail: string }>('/auth/employee/password-reset/', { employee_number: card.trim() });
      setStatus(data.detail);
      setPassword('');
      setConfirmation('');
      if (reset) window.history.replaceState(null, '', window.location.pathname);
    } catch (failure) {
      setError(getApiErrorMessage(failure, 'Не удалось восстановить пароль. Повторите попытку.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="brand-mark"><img src={`${import.meta.env.BASE_URL}annona.svg`} alt="" /></div>
        <div className="login-heading">
          <h1>{reset ? 'Задайте новый пароль' : 'Восстановление пароля'}</h1>
          {!reset && <p>Укажите номер карты. Ссылка придёт на почту, привязанную к вашему профилю.</p>}
        </div>

        {status && <p className="login-notice" role="status">{status}</p>}
        {!ready && !error && <p role="status">Проверяем ссылку…</p>}
        {ready && !status && (
          <form className="login-form" onSubmit={submit}>
            {reset ? (
              <>
                <label htmlFor="reset-password">Новый пароль</label>
                <input id="reset-password" type="password" autoComplete="new-password" value={password}
                  onChange={(event) => setPassword(event.target.value)} minLength={8} required />
                <label htmlFor="reset-confirmation">Повторите пароль</label>
                <input id="reset-confirmation" type="password" autoComplete="new-password" value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)} minLength={8} required />

                {consentDocument && (
                  <div className="privacy-consent">
                    <label>
                      <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} required />
                      <span>Я ознакомился с политикой и даю согласие на обработку моих персональных данных.</span>
                    </label>
                    <div className="privacy-consent-links">
                      <details>
                        <summary>Текст согласия</summary>
                        <iframe className="consent-document-frame" title="Текст согласия" sandbox="" srcDoc={consentDocument} />
                      </details>
                      <a href="/privacy-policy/" target="_blank" rel="noopener noreferrer">Политика обработки персональных данных</a>
                    </div>
                  </div>
                )}
              </>
            ) : (
              <>
                <label htmlFor="reset-card">Номер карты клиента</label>
                <input id="reset-card" value={card} onChange={(event) => setCard(event.target.value)} maxLength={50} required />
              </>
            )}

            <button type="submit" className="primary-button login-submit" disabled={busy || (Boolean(consentDocument) && !consent)}>
              {busy ? 'Подождите…' : reset ? 'Сохранить пароль' : 'Отправить ссылку'}
            </button>
          </form>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
        <nav className="login-links" aria-label="Вход и восстановление">
          <Link to="/employee/login">Вернуться ко входу</Link>
          {reset && error && <Link to="/employee/forgot-password">Запросить новое письмо</Link>}
        </nav>
      </section>
    </main>
  );
}
