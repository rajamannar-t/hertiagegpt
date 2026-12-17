import React, { useEffect, useRef, useState } from 'react';
import { currentUser, login, logout, register } from './auth.js';

function AuthForm({ initialError, onSuccess }) {
  const [mode, setMode] = useState('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(initialError);
  const active = useRef(null);
  useEffect(() => () => active.current?.abort(), []);
  const signup = mode === 'register';

  async function submit(event) {
    event.preventDefault();
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError('');
    try {
      const user = signup ? await register({ displayName: name.trim(), email: email.trim(), password }, controller.signal)
        : await login({ email: email.trim(), password }, controller.signal);
      if (!controller.signal.aborted) { setPassword(''); onSuccess(user); }
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message || 'Unable to sign in. Please try again.');
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  function changeMode() { setMode(signup ? 'login' : 'register'); setPassword(''); setError(''); }

  return <main className="auth-layout">
    <section className="auth-intro">
      <div className="brand"><div className="brand-mark" aria-hidden="true"><i/><i/><i/><i/></div>
        <div><strong>Heritage<span>GPT</span></strong><small>ANDHRA PRADESH</small></div></div>
      <div><h1>Discover the stories of Andhra Pradesh.</h1>
        <p>Explore heritage, history and culture with source-grounded answers in English and Telugu.</p></div>
    </section>
    <section className="auth-main">
      <form className="auth-form" onSubmit={submit}>
        <h2>{signup ? 'Create an account' : 'Welcome back'}</h2>
        <p>{signup ? 'Create an account to start exploring.' : 'Sign in to your HeritageGPT account.'}</p>
        {error && <div className="auth-error" role="alert">{error}</div>}
        {signup && <label>Display name<input required autoComplete="name" maxLength={80} value={name}
          disabled={busy} onChange={event => setName(event.target.value)}/></label>}
        <label>Email address<input type="email" required autoComplete="email" maxLength={254} value={email}
          disabled={busy} onChange={event => setEmail(event.target.value)}/></label>
        <label>Password<input type="password" required minLength={signup ? 12 : undefined} maxLength={72}
          autoComplete={signup ? 'new-password' : 'current-password'} value={password}
          disabled={busy} onChange={event => setPassword(event.target.value)}/></label>
        {signup && <small className="password-hint">Use at least 12 characters, up to 72 UTF-8 bytes.</small>}
        <button type="submit" className="auth-submit" disabled={busy}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}</button>
        <p className="auth-switch">{signup ? 'Already have an account?' : 'New to HeritageGPT?'}{' '}
          <button type="button" disabled={busy} onClick={changeMode}>{signup ? 'Sign in' : 'Create an account'}</button></p>
      </form>
    </section>
  </main>;
}

export default function AuthGate({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [message, setMessage] = useState('');
  const [logoutBusy, setLogoutBusy] = useState(false);
  const [logoutError, setLogoutError] = useState('');
  const check = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    check.current = controller;
    currentUser(controller.signal).then(profile => {
      if (!controller.signal.aborted) setUser(profile);
    }).catch(error => {
      if (!controller.signal.aborted && error.status !== 401) setMessage(error.message);
    }).finally(() => { if (!controller.signal.aborted) setChecking(false); });
    return () => controller.abort();
  }, []);

  function expired() {
    setUser(null); setMessage('Your session expired. Please sign in again.'); setLogoutError('');
  }

  async function signOut() {
    if (logoutBusy) return;
    setLogoutBusy(true); setLogoutError('');
    try { await logout(); setUser(null); setMessage(''); }
    catch (err) {
      if (err.status === 401) expired();
      else setLogoutError(err.message || 'Sign out failed. Please try again.');
    } finally { setLogoutBusy(false); }
  }

  if (checking) return <div className="auth-loading" role="status"><span className="spinner"/> Checking your session…</div>;
  if (!user) return <AuthForm initialError={message} onSuccess={profile => { setUser(profile); setMessage(''); }}/>;
  return <>
    {logoutError && <div className="auth-global-error" role="alert">{logoutError}
      <button type="button" onClick={() => setLogoutError('')} aria-label="Dismiss sign-out error">×</button></div>}
    {children(user, signOut, logoutBusy, expired)}
  </>;
}
