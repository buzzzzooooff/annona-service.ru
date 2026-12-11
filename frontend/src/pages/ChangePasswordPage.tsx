
import { useRef, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { api } from '../api';
import { useAuth } from '../auth';

export default function ChangePasswordPage() {
  const { user, loading, refreshUser } = useAuth();
  const navigate = useNavigate();
  const form = useRef<HTMLFormElement>(null);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [privacyConsent, setPrivacyConsent] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (loading) {
    return <div className="loading-screen">Загрузка...</div>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!user.is_first_login) {
    return <Navigate to="/dashboard" replace />;
  }

  async function savePassword() {
    if (submitting || !form.current?.reportValidity()) return;
    setError('');

    if (newPassword.length < 8) {
      setError('Новый пароль должен содержать не менее 8 символов.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setError('Новые пароли не совпадают.');
      return;
    }

    setSubmitting(true);

    try {
      await api.post('/auth/change-password/', {
        current_password: currentPassword,
        new_password: newPassword,
        new_password_confirm: confirmPassword,
        ...(user?.requires_privacy_consent && { privacy_consent: privacyConsent }),
      });

      await refreshUser();
      navigate('/dashboard', { replace: true });
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const data = err.response?.data;
        setError(
          data?.detail ||
          data?.current_password?.[0] ||
          data?.new_password?.[0] ||
          data?.privacy_consent?.[0] ||
          'Не удалось изменить пароль. Проверьте введённые данные.',
        );
      } else {
        setError('Произошла ошибка. Попробуйте ещё раз.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="brand-mark">
          <img src={`${import.meta.env.BASE_URL}annona.svg`} alt="" />
        </div>

        <div className="login-heading">
          <h1>{user.role === 'employee' ? 'Завершите первый вход' : 'Создайте новый пароль'}</h1>
          <p>
            {user.requires_privacy_consent
              ? 'Задайте постоянный пароль и ознакомьтесь с документами об обработке персональных данных.'
              : 'Замените временный пароль постоянным. Он понадобится для следующих входов по логину.'}
          </p>
        </div>

        <form ref={form} onSubmit={(event) => event.preventDefault()} className="login-form"
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing && event.target instanceof HTMLInputElement
              && event.target.type === 'password') {
              event.preventDefault();
              void savePassword();
            }
          }}>
          <input type="hidden" name="username" autoComplete="username" value={user.username} />
          <label htmlFor="current-password">Текущий пароль</label>
          <input
            id="current-password"
            name="current_password"
            type="password"
            autoComplete="current-password"
            value={currentPassword}
            onChange={(event) => setCurrentPassword(event.target.value)}
            required
          />

          <label htmlFor="new-password">Новый пароль</label>
          <input
            id="new-password"
            name="new_password"
            type="password"
            autoComplete="new-password"
            value={newPassword}
            onChange={(event) => setNewPassword(event.target.value)}
            required
            minLength={8}
          />

          <label htmlFor="confirm-password">Повторите новый пароль</label>
          <input
            id="confirm-password"
            name="new_password_confirm"
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            required
            minLength={8}
          />

          {user.requires_privacy_consent && (
            <section className="privacy-consent" aria-labelledby="privacy-consent-title">
              <h2 id="privacy-consent-title">Персональные данные</h2>
              <label>
                <input
                  type="checkbox"
                  checked={privacyConsent}
                  onChange={(event) => setPrivacyConsent(event.target.checked)}
                  required
                />
                <span>Я ознакомился с политикой и даю согласие на обработку моих персональных данных.</span>
              </label>
              <div className="privacy-consent-links">
                <a href="/privacy-consent/" target="_blank" rel="noopener noreferrer">Текст согласия</a>
                <a href="/privacy-policy/" target="_blank" rel="noopener noreferrer">Политика обработки персональных данных</a>
              </div>
            </section>
          )}

          {error && <div className="form-error" role="alert">{error}</div>}

          <button
            className="primary-button login-submit"
            type="button"
            onClick={() => void savePassword()}
            disabled={submitting || (user.requires_privacy_consent && !privacyConsent)}
          >
            {submitting ? 'Сохранение…' : user.role === 'employee' ? 'Сохранить пароль и войти' : 'Сохранить пароль'}
          </button>
        </form>
        {!user.requires_privacy_consent && (
          <p className="login-footer">
            <a className="privacy-link" href="/privacy-policy/" target="_blank" rel="noopener noreferrer">
              Политика обработки персональных данных
            </a>
          </p>
        )}
      </section>
    </main>
  );
}
