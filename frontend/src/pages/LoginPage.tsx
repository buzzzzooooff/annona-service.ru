
import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../auth';
import { getApiErrorMessage } from '../api';

export default function LoginPage({ employee = false }: { employee?: boolean }) {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [privacyConsent, setPrivacyConsent] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (loading) {
    return <div className="loading-screen">Загрузка...</div>;
  }

  if (user) {
    return (
      <Navigate
        to={user.is_first_login ? '/change-password' : '/dashboard'}
        replace
      />
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      await login(username.trim(), password, employee, privacyConsent);
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setError(getApiErrorMessage(error, employee
        ? 'Не удалось войти. Проверьте номер карты и пароль.'
        : 'Не удалось войти. Проверьте логин и пароль.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page login-page-split">
      <aside className="login-brand-panel" aria-label="Аннона Сервис">
        <div className="login-brand-lockup">
          <div className="brand-mark"><img src={`${import.meta.env.BASE_URL}annona.svg`} alt="" /></div>
          <strong>Аннона Сервис</strong>
        </div>
        <p>Корпоративное<br />питание</p>
        <div className="login-brand-art" aria-hidden="true"><span /></div>
      </aside>
      <section className="login-card">
        <div className="brand-mark">
          <img src={`${import.meta.env.BASE_URL}annona.svg`} alt="" />
        </div>

        <div className="login-heading">
          <h1>Вход в «Аннона Сервис»</h1>
          <p>{employee
            ? 'Введите номер карты клиента и пароль. Для первого входа используйте временный пароль.'
            : 'Введите логин и пароль.'}</p>
        </div>

        <form onSubmit={handleSubmit} className="login-form">
            <>
              <label htmlFor="username">{employee ? 'Номер карты клиента' : 'Логин'}</label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                required
              />
            </>

          <label htmlFor="password">Пароль</label>
          <div className="password-field">
            <input
              id="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              placeholder="Введите пароль"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'}
            >
              {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
            </button>
          </div>

          {employee && (
            <section className="privacy-consent" aria-labelledby="card-consent-title">
              <h2 id="card-consent-title">Персональные данные</h2>
              <label>
                <input type="checkbox" checked={privacyConsent} onChange={(event) => setPrivacyConsent(event.target.checked)} required />
                <span>Я ознакомился с политикой и даю согласие на обработку моих персональных данных.</span>
              </label>
              <div className="privacy-consent-links">
                <a href="/privacy-consent/?preview=1" target="_blank" rel="noopener noreferrer">Текст согласия</a>
                <a href="/privacy-policy/" target="_blank" rel="noopener noreferrer">Политика обработки персональных данных</a>
              </div>
            </section>
          )}

          {error && <div className="form-error" role="alert">{error}</div>}

          <button
            className="primary-button login-submit"
            type="submit"
            disabled={submitting || (employee && !privacyConsent)}
          >
            {submitting ? 'Проверяем данные…' : employee ? 'Продолжить' : 'Войти'}
          </button>
        </form>

        <nav className="login-links" aria-label="Варианты входа">
          {!employee && <Link to="/employee/forgot-password">Забыли пароль?</Link>}
          <Link to={employee ? '/login' : '/employee/login'}>
            {employee ? 'Войти по логину' : 'Войти по номеру карты'}
          </Link>
        </nav>

        {!employee && <p className="login-footer">
          <a className="privacy-link" href="/privacy-policy/" target="_blank" rel="noopener noreferrer">
            Политика обработки персональных данных
          </a>
        </p>}
      </section>
    </main>
  );
}
