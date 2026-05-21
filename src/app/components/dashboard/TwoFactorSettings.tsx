import { useState } from 'react';
import { Shield, ShieldCheck, ShieldOff, Copy, RefreshCw, CheckCircle, KeyRound, Eye, EyeOff } from 'lucide-react';
import { Card } from '../ui/card';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { useAuth } from '../../../contexts/AuthContext';
import { authService } from '../../../services';
import { getAccessToken } from '../../../services/api';

const API = import.meta.env.VITE_BACKEND_URL || window.location.origin;

function apiFetch(path: string, options: RequestInit = {}) {
  const token = getAccessToken();
  return fetch(`${API}/api/v1/auth${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });
}

type Step = 'idle' | 'setup' | 'verify' | 'done' | 'disable' | 'backup';

export function TwoFactorSettings() {
  const { user } = useAuth();
  const [step, setStep] = useState<Step>('idle');
  const [qrCode, setQrCode] = useState('');
  const [secret, setSecret] = useState('');
  const [code, setCode] = useState('');
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [totpEnabled, setTotpEnabled] = useState(user?.totpEnabled ?? false);

  const clearError = () => setError('');

  const handleSetup = async () => {
    setLoading(true);
    clearError();
    try {
      const res = await apiFetch('/2fa/setup', { method: 'POST' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Setup failed');
      setQrCode(data.qr_code);
      setSecret(data.secret);
      setStep('setup');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async () => {
    if (code.length !== 6) { setError('Enter a 6-digit code'); return; }
    setLoading(true);
    clearError();
    try {
      const res = await apiFetch('/2fa/verify-setup', {
        method: 'POST',
        body: JSON.stringify({ code }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Verification failed');
      setBackupCodes(data.backup_codes);
      setTotpEnabled(true);
      setStep('done');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDisable = async () => {
    if (!password) { setError('Enter your password'); return; }
    setLoading(true);
    clearError();
    try {
      const res = await apiFetch('/2fa/disable', {
        method: 'POST',
        body: JSON.stringify({ password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Failed to disable 2FA');
      setTotpEnabled(false);
      setPassword('');
      setStep('idle');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerateBackup = async () => {
    if (code.length !== 6) { setError('Enter a 6-digit TOTP code to confirm'); return; }
    setLoading(true);
    clearError();
    try {
      const res = await apiFetch('/2fa/backup-codes', {
        method: 'POST',
        body: JSON.stringify({ code }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Failed to regenerate codes');
      setBackupCodes(data.backup_codes);
      setCode('');
      setStep('done');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const copySecret = () => {
    navigator.clipboard.writeText(secret);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-xl">
      <div className="flex items-center gap-3 mb-2">
        <ShieldCheck className="w-6 h-6 text-[#003087]" />
        <h2 className="text-xl font-semibold text-[#003087]">Two-Factor Authentication</h2>
        {totpEnabled
          ? <Badge className="bg-[#00A651]">Enabled</Badge>
          : <Badge variant="outline" className="border-gray-400 text-gray-500">Disabled</Badge>
        }
      </div>

      {/* Status Card */}
      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        {step === 'idle' && (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              {totpEnabled
                ? 'Two-factor authentication is active. Your account is protected with a TOTP authenticator app.'
                : 'Add an extra layer of security. You\'ll need a TOTP app like Google Authenticator, Authy, or 1Password.'}
            </p>
            {totpEnabled ? (
              <div className="flex gap-3">
                <Button
                  variant="outline"
                  className="border-[#E31E24] text-[#E31E24] hover:bg-[#E31E24]/5"
                  onClick={() => { setStep('disable'); clearError(); }}
                >
                  <ShieldOff className="w-4 h-4 mr-2" />
                  Disable 2FA
                </Button>
                <Button
                  variant="outline"
                  className="border-[#003087] text-[#003087]"
                  onClick={() => { setStep('backup'); setCode(''); clearError(); }}
                >
                  <RefreshCw className="w-4 h-4 mr-2" />
                  Regenerate Backup Codes
                </Button>
              </div>
            ) : (
              <Button
                className="bg-[#003087] hover:bg-[#003087]/90"
                onClick={handleSetup}
                disabled={loading}
              >
                <Shield className="w-4 h-4 mr-2" />
                {loading ? 'Setting up…' : 'Enable 2FA'}
              </Button>
            )}
            {error && <p className="text-sm text-[#E31E24]">{error}</p>}
          </div>
        )}

        {step === 'setup' && (
          <div className="space-y-5">
            <p className="text-sm font-medium text-foreground">Step 1 — Scan this QR code with your authenticator app</p>
            {qrCode && (
              <div className="flex flex-col items-center gap-3">
                <img src={qrCode} alt="TOTP QR Code" className="w-48 h-48 border border-gray-200 rounded-lg p-2 bg-white" />
                <div className="flex items-center gap-2 p-2 bg-gray-50 rounded-lg w-full">
                  <code className="text-xs font-mono text-muted-foreground flex-1 break-all">{secret}</code>
                  <button onClick={copySecret} className="shrink-0 text-[#003087] hover:opacity-70">
                    {copied ? <CheckCircle className="w-4 h-4 text-[#00A651]" /> : <Copy className="w-4 h-4" />}
                  </button>
                </div>
                <p className="text-xs text-muted-foreground">Can't scan? Enter the key manually in your app.</p>
              </div>
            )}
            <div>
              <p className="text-sm font-medium mb-2">Step 2 — Enter the 6-digit code from your app</p>
              <div className="flex gap-3">
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  value={code}
                  onChange={e => { setCode(e.target.value.replace(/\D/g, '')); clearError(); }}
                  placeholder="000000"
                  className="w-36 px-3 py-2 border border-gray-200 rounded-lg text-center text-lg font-mono tracking-widest focus:outline-none focus:border-[#003087]"
                />
                <Button
                  className="bg-[#003087] hover:bg-[#003087]/90"
                  onClick={handleVerify}
                  disabled={loading || code.length !== 6}
                >
                  {loading ? 'Verifying…' : 'Verify & Activate'}
                </Button>
              </div>
            </div>
            {error && <p className="text-sm text-[#E31E24]">{error}</p>}
            <Button variant="ghost" className="text-muted-foreground" onClick={() => { setStep('idle'); clearError(); }}>
              Cancel
            </Button>
          </div>
        )}

        {step === 'done' && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-[#00A651]">
              <CheckCircle className="w-5 h-5" />
              <p className="font-semibold">2FA enabled successfully!</p>
            </div>
            <div>
              <p className="text-sm font-medium mb-2">Save your backup codes</p>
              <p className="text-xs text-muted-foreground mb-3">
                Store these in a safe place. Each code can only be used once if you lose access to your authenticator app.
              </p>
              <div className="grid grid-cols-4 gap-2">
                {backupCodes.map((c, i) => (
                  <code key={i} className="text-xs font-mono bg-gray-50 border border-gray-200 rounded px-2 py-1.5 text-center">
                    {c}
                  </code>
                ))}
              </div>
            </div>
            <Button className="bg-[#003087] hover:bg-[#003087]/90" onClick={() => setStep('idle')}>
              Done
            </Button>
          </div>
        )}

        {step === 'disable' && (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">Enter your account password to disable 2FA.</p>
            <input
              type="password"
              value={password}
              onChange={e => { setPassword(e.target.value); clearError(); }}
              placeholder="Your password"
              className="w-full px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:border-[#003087]"
            />
            {error && <p className="text-sm text-[#E31E24]">{error}</p>}
            <div className="flex gap-3">
              <Button
                className="bg-[#E31E24] hover:bg-[#E31E24]/90"
                onClick={handleDisable}
                disabled={loading}
              >
                {loading ? 'Disabling…' : 'Confirm Disable'}
              </Button>
              <Button variant="ghost" onClick={() => { setStep('idle'); clearError(); }}>Cancel</Button>
            </div>
          </div>
        )}

        {step === 'backup' && (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Enter your current TOTP code to generate new backup codes. This will invalidate the old ones.
            </p>
            <div className="flex gap-3">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={code}
                onChange={e => { setCode(e.target.value.replace(/\D/g, '')); clearError(); }}
                placeholder="000000"
                className="w-36 px-3 py-2 border border-gray-200 rounded-lg text-center text-lg font-mono tracking-widest focus:outline-none focus:border-[#003087]"
              />
              <Button
                className="bg-[#003087] hover:bg-[#003087]/90"
                onClick={handleRegenerateBackup}
                disabled={loading || code.length !== 6}
              >
                {loading ? 'Generating…' : 'Generate New Codes'}
              </Button>
            </div>
            {error && <p className="text-sm text-[#E31E24]">{error}</p>}
            <Button variant="ghost" onClick={() => { setStep('idle'); clearError(); }}>Cancel</Button>
          </div>
        )}
      </Card>

      {/* How it works info */}
      <Card className="p-4 bg-[#003087]/5 border border-[#003087]/15">
        <p className="text-xs font-semibold text-[#003087] mb-2">How 2FA protects your account</p>
        <ul className="space-y-1">
          {[
            'After entering your password, you\'ll be prompted for a 6-digit code',
            'The code is generated by your authenticator app every 30 seconds',
            'Even if your password is stolen, no one can log in without your phone',
            'Backup codes let you recover access if you lose your device',
          ].map((t, i) => (
            <li key={i} className="text-xs text-muted-foreground flex gap-2">
              <span className="text-[#003087] mt-0.5">•</span>{t}
            </li>
          ))}
        </ul>
      </Card>

      <ChangePasswordCard />
    </div>
  );
}

function ChangePasswordCard() {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNext, setShowNext] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  const reset = () => { setCurrent(''); setNext(''); setConfirm(''); setError(''); setSuccess(false); };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess(false);

    if (next.length < 8) { setError('New password must be at least 8 characters'); return; }
    if (next !== confirm) { setError('New passwords do not match'); return; }
    if (next === current) { setError('New password must be different from current password'); return; }

    setLoading(true);
    try {
      const res = await authService.changePassword(current, next);
      if (res.error) throw new Error(res.error);
      setSuccess(true);
      reset();
    } catch (e: any) {
      setError(e.message || 'Failed to change password');
    } finally {
      setLoading(false);
    }
  };

  const strength = (() => {
    if (!next) return null;
    let score = 0;
    if (next.length >= 8) score++;
    if (next.length >= 12) score++;
    if (/[A-Z]/.test(next)) score++;
    if (/[0-9]/.test(next)) score++;
    if (/[^A-Za-z0-9]/.test(next)) score++;
    if (score <= 1) return { label: 'Weak', color: '#E31E24', width: '20%' };
    if (score <= 2) return { label: 'Fair', color: '#D4AF37', width: '45%' };
    if (score <= 3) return { label: 'Good', color: '#003087', width: '65%' };
    return { label: 'Strong', color: '#00A651', width: '100%' };
  })();

  return (
    <div>
      <div className="flex items-center gap-3 mb-2">
        <KeyRound className="w-6 h-6 text-[#003087]" />
        <h2 className="text-xl font-semibold text-[#003087]">Change Password</h2>
      </div>

      <Card className="p-6 bg-white/70 backdrop-blur-xl border border-white/30 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
        {success ? (
          <div className="flex items-center gap-3 text-[#00A651]">
            <CheckCircle className="w-5 h-5" />
            <p className="font-medium">Password changed successfully.</p>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Current password */}
            <div>
              <label className="text-sm font-medium text-foreground block mb-1">Current Password</label>
              <div className="relative">
                <input
                  type={showCurrent ? 'text' : 'password'}
                  value={current}
                  onChange={e => setCurrent(e.target.value)}
                  className="w-full px-3 py-2 pr-10 border border-gray-200 rounded-lg focus:outline-none focus:border-[#003087] text-sm"
                  placeholder="Enter current password"
                  required
                  disabled={loading}
                />
                <button type="button" onClick={() => setShowCurrent(v => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                  {showCurrent ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* New password */}
            <div>
              <label className="text-sm font-medium text-foreground block mb-1">New Password</label>
              <div className="relative">
                <input
                  type={showNext ? 'text' : 'password'}
                  value={next}
                  onChange={e => { setNext(e.target.value); setError(''); }}
                  className="w-full px-3 py-2 pr-10 border border-gray-200 rounded-lg focus:outline-none focus:border-[#003087] text-sm"
                  placeholder="At least 8 characters"
                  required
                  disabled={loading}
                />
                <button type="button" onClick={() => setShowNext(v => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
                  {showNext ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {/* Strength bar */}
              {strength && (
                <div className="mt-1.5">
                  <div className="h-1 bg-gray-100 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: strength.width, backgroundColor: strength.color }}
                    />
                  </div>
                  <p className="text-xs mt-0.5" style={{ color: strength.color }}>{strength.label}</p>
                </div>
              )}
            </div>

            {/* Confirm new password */}
            <div>
              <label className="text-sm font-medium text-foreground block mb-1">Confirm New Password</label>
              <input
                type="password"
                value={confirm}
                onChange={e => { setConfirm(e.target.value); setError(''); }}
                className="w-full px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:border-[#003087] text-sm"
                placeholder="Repeat new password"
                required
                disabled={loading}
              />
              {confirm && next && confirm !== next && (
                <p className="text-xs text-[#E31E24] mt-1">Passwords do not match</p>
              )}
            </div>

            {error && <p className="text-sm text-[#E31E24]">{error}</p>}

            <div className="flex gap-3 pt-1">
              <Button
                type="submit"
                className="bg-[#003087] hover:bg-[#003087]/90"
                disabled={loading || !current || !next || next !== confirm}
              >
                {loading ? 'Saving…' : 'Change Password'}
              </Button>
              <Button type="button" variant="ghost" onClick={reset} disabled={loading}>
                Clear
              </Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}
