import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, KeyRound, Lock, Mail, ShieldCheck, Sparkles, User } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';

export const LoginPage = () => {
  const navigate = useNavigate();
  const { login, sendLoginOtp, verifyLoginOtp, loginWithTotp } = useAuth();

  const [loginMode, setLoginMode] = useState<'otp' | 'password' | 'totp'>('otp');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [otpEmail, setOtpEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [resendIn, setResendIn] = useState(0);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [needs2FA, setNeeds2FA] = useState(false);
  const [totpCode, setTotpCode] = useState('');
  const [totpUsername, setTotpUsername] = useState('');
  const [totpOnlyCode, setTotpOnlyCode] = useState('');

  useEffect(() => {
    if (resendIn <= 0) return;
    const timer = window.setTimeout(() => setResendIn((value) => Math.max(value - 1, 0)), 1000);
    return () => window.clearTimeout(timer);
  }, [resendIn]);

  const resetMessages = () => {
    setError('');
    setNotice('');
  };

  const handlePasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    resetMessages();
    setIsLoading(true);
    try {
      const result = await login(username, password, needs2FA ? totpCode : undefined);
      if (result?.requires_2fa) {
        setNeeds2FA(true);
      } else {
        navigate('/dashboard');
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Invalid credentials. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendOtp = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!otpEmail.trim() || isLoading || resendIn > 0) return;
    resetMessages();
    setIsLoading(true);
    try {
      await sendLoginOtp(otpEmail.trim());
      setOtpSent(true);
      setResendIn(60);
      setNotice('If an active AURA account exists for that email, a verification code has been sent.');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not send verification code.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (otpCode.length !== 6 || isLoading) return;
    resetMessages();
    setIsLoading(true);
    try {
      await verifyLoginOtp(otpEmail.trim(), otpCode);
      navigate('/dashboard');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Invalid verification code.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleTotpOnlyLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!totpUsername.trim() || totpOnlyCode.length !== 6 || isLoading) return;
    resetMessages();
    setIsLoading(true);
    try {
      await loginWithTotp(totpUsername.trim(), totpOnlyCode);
      navigate('/dashboard');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Invalid username or authentication code.');
    } finally {
      setIsLoading(false);
    }
  };

  const switchMode = (mode: 'otp' | 'password' | 'totp') => {
    setLoginMode(mode);
    setNeeds2FA(false);
    resetMessages();
  };

  return (
    <div className="min-h-screen flex">
      <div className="hidden lg:flex lg:w-1/2 bg-gradient-to-br from-[#003087] via-[#003087] to-[#00A651] p-12 flex-col justify-between text-white relative overflow-hidden">
        <div className="absolute inset-0 opacity-10">
          <div className="absolute top-20 left-20 w-64 h-64 bg-white rounded-full blur-3xl" />
          <div className="absolute bottom-20 right-20 w-96 h-96 bg-[#D4AF37] rounded-full blur-3xl" />
        </div>

        <div className="relative z-10">
          <div className="flex items-center gap-3 mb-8">
            <div className="w-12 h-12 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center">
              <Sparkles className="w-7 h-7 text-[#D4AF37]" />
            </div>
            <div>
              <h1 className="text-2xl font-bold">AURA</h1>
              <p className="text-sm text-white/80">Autonomous Audit Intelligence</p>
            </div>
          </div>

          <div className="space-y-6 mt-16">
            <div>
              <h2 className="text-4xl font-bold mb-4">Welcome to the Future of Internal Auditing</h2>
              <p className="text-lg text-white/90 leading-relaxed">
                AI-powered audit management powered by local LLM models. Secure, intelligent, and
                compliant with Ecobank standards.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4 mt-12">
              <div className="p-4 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
                <div className="text-3xl font-bold mb-1">100%</div>
                <div className="text-sm text-white/80">Air-Gapped Security</div>
              </div>
              <div className="p-4 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
                <div className="text-3xl font-bold mb-1">24/7</div>
                <div className="text-sm text-white/80">AI Agent Availability</div>
              </div>
              <div className="p-4 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
                <div className="text-3xl font-bold mb-1">6+</div>
                <div className="text-sm text-white/80">Specialized Agents</div>
              </div>
              <div className="p-4 bg-white/10 backdrop-blur-sm rounded-lg border border-white/20">
                <div className="text-3xl font-bold mb-1">Local</div>
                <div className="text-sm text-white/80">LLM Processing</div>
              </div>
            </div>
          </div>
        </div>

        <div className="relative z-10 text-sm text-white/60">
          EPI Internal Audit Division | Powered by local AI models
        </div>
      </div>

      <div className="flex-1 flex items-center justify-center p-8 bg-gray-50">
        <div className="w-full max-w-md">
          <div className="bg-white rounded-2xl shadow-xl p-8">
            <div className="text-center mb-8">
              <div className="w-16 h-16 bg-gradient-to-br from-[#003087] to-[#00A651] rounded-2xl flex items-center justify-center mx-auto mb-4">
                <Sparkles className="w-8 h-8 text-white" />
              </div>
              <h2 className="text-2xl font-bold text-[#003087]">
                {needs2FA ? 'Verify Your Identity' : 'Sign In to AURA'}
              </h2>
              <p className="text-sm text-muted-foreground mt-2">
                {needs2FA
                  ? 'Step 2 of 2 - Two-Factor Authentication'
                  : loginMode === 'otp'
                    ? 'Use the code sent to your Ecobank email'
                    : loginMode === 'totp'
                      ? 'Sign in with your authenticator app code'
                      : 'Enter your AD credentials to sign in'}
              </p>
            </div>

            {!needs2FA && (
              <div className="grid grid-cols-3 gap-2 p-1 bg-gray-100 rounded-lg mb-6">
                <button
                  type="button"
                  onClick={() => switchMode('otp')}
                  className={`h-10 rounded-md text-xs sm:text-sm font-medium transition-colors ${
                    loginMode === 'otp' ? 'bg-white text-[#003087] shadow-sm' : 'text-gray-600 hover:text-[#003087]'
                  }`}
                >
                  Email Code
                </button>
                <button
                  type="button"
                  onClick={() => switchMode('password')}
                  className={`h-10 rounded-md text-xs sm:text-sm font-medium transition-colors ${
                    loginMode === 'password' ? 'bg-white text-[#003087] shadow-sm' : 'text-gray-600 hover:text-[#003087]'
                  }`}
                >
                  AD
                </button>
                <button
                  type="button"
                  onClick={() => switchMode('totp')}
                  className={`h-10 rounded-md text-xs sm:text-sm font-medium transition-colors ${
                    loginMode === 'totp' ? 'bg-white text-[#003087] shadow-sm' : 'text-gray-600 hover:text-[#003087]'
                  }`}
                >
                  TOTP
                </button>
              </div>
            )}

            {error && (
              <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-start gap-3">
                <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
                <p className="text-sm text-red-800">{error}</p>
              </div>
            )}

            {notice && !error && (
              <div className="mb-6 p-4 bg-blue-50 border border-blue-200 rounded-lg flex items-start gap-3">
                <ShieldCheck className="w-5 h-5 text-[#003087] flex-shrink-0 mt-0.5" />
                <p className="text-sm text-[#003087]">{notice}</p>
              </div>
            )}

            {loginMode === 'otp' && !needs2FA ? (
              <form onSubmit={otpSent ? handleVerifyOtp : handleSendOtp} className="space-y-5">
                <div>
                  <Label htmlFor="otp-email" className="text-sm font-medium text-gray-700">
                    Email
                  </Label>
                  <div className="relative mt-1">
                    <Mail className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <Input
                      id="otp-email"
                      type="email"
                      value={otpEmail}
                      onChange={(e) => setOtpEmail(e.target.value)}
                      placeholder="name@ecobank.com"
                      className="pl-10 h-11"
                      required
                      disabled={isLoading || otpSent}
                    />
                  </div>
                </div>

                {otpSent && (
                  <div>
                    <Label htmlFor="otp-code" className="text-sm font-medium text-gray-700">
                      Verification Code
                    </Label>
                    <div className="relative mt-1">
                      <KeyRound className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                      <Input
                        id="otp-code"
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                        placeholder="000000"
                        className="pl-10 h-11 text-center text-xl font-mono tracking-widest"
                        autoFocus
                        disabled={isLoading}
                      />
                    </div>
                  </div>
                )}

                <Button
                  type="submit"
                  className="w-full h-11 bg-[#003087] hover:bg-[#003087]/90 text-white"
                  disabled={isLoading || !otpEmail.trim() || (otpSent && otpCode.length !== 6)}
                >
                  {isLoading ? (
                    <div className="flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      {otpSent ? 'Verifying...' : 'Sending...'}
                    </div>
                  ) : otpSent ? (
                    'Verify Code'
                  ) : (
                    'Send Code'
                  )}
                </Button>

                {otpSent && (
                  <div className="flex items-center justify-between text-xs">
                    <button
                      type="button"
                      onClick={() => {
                        setOtpSent(false);
                        setOtpCode('');
                        setOtpEmail('');
                        resetMessages();
                      }}
                      className="text-[#003087] hover:underline"
                    >
                      Use another email
                    </button>
                    <button
                      type="button"
                      onClick={() => handleSendOtp()}
                      disabled={resendIn > 0 || isLoading}
                      className="text-[#003087] hover:underline disabled:text-gray-400 disabled:no-underline"
                    >
                      {resendIn > 0 ? `Resend in ${resendIn}s` : 'Resend code'}
                    </button>
                  </div>
                )}
              </form>
            ) : loginMode === 'totp' && !needs2FA ? (
              <form onSubmit={handleTotpOnlyLogin} className="space-y-5">
                <div>
                  <Label htmlFor="totp-username" className="text-sm font-medium text-gray-700">
                    Username
                  </Label>
                  <div className="relative mt-1">
                    <User className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <Input
                      id="totp-username"
                      type="text"
                      value={totpUsername}
                      onChange={(e) => setTotpUsername(e.target.value)}
                      placeholder="your.username"
                      className="pl-10 h-11"
                      required
                      disabled={isLoading}
                    />
                  </div>
                </div>

                <div>
                  <Label htmlFor="totp-only-code" className="text-sm font-medium text-gray-700">
                    Authenticator Code
                  </Label>
                  <div className="relative mt-1">
                    <ShieldCheck className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                    <Input
                      id="totp-only-code"
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={totpOnlyCode}
                      onChange={(e) => setTotpOnlyCode(e.target.value.replace(/\D/g, ''))}
                      placeholder="000000"
                      className="pl-10 h-11 text-center text-xl font-mono tracking-widest"
                      autoFocus
                      disabled={isLoading}
                    />
                  </div>
                  <p className="text-xs text-muted-foreground mt-1.5">
                    Enter the 6-digit code from your authenticator app. No password needed.
                  </p>
                </div>

                <Button
                  type="submit"
                  className="w-full h-11 bg-[#003087] hover:bg-[#003087]/90 text-white"
                  disabled={isLoading || !totpUsername.trim() || totpOnlyCode.length !== 6}
                >
                  {isLoading ? (
                    <div className="flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      Verifying...
                    </div>
                  ) : (
                    'Sign In'
                  )}
                </Button>
              </form>
            ) : (
              <form onSubmit={handlePasswordLogin} className="space-y-5">
                {!needs2FA ? (
                  <>
                    <div>
                      <Label htmlFor="username" className="text-sm font-medium text-gray-700">
                        Username
                      </Label>
                      <div className="relative mt-1">
                        <User className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                        <Input
                          id="username"
                          type="text"
                          value={username}
                          onChange={(e) => setUsername(e.target.value)}
                          placeholder="your.username"
                          className="pl-10 h-11"
                          required
                          disabled={isLoading}
                        />
                      </div>
                    </div>

                    <div>
                      <Label htmlFor="password" className="text-sm font-medium text-gray-700">
                        Password
                      </Label>
                      <div className="relative mt-1">
                        <Lock className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
                        <Input
                          id="password"
                          type="password"
                          value={password}
                          onChange={(e) => setPassword(e.target.value)}
                          placeholder="Password"
                          className="pl-10 h-11"
                          required
                          disabled={isLoading}
                        />
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="space-y-4">
                    <div className="flex items-center gap-3 p-4 bg-blue-50 rounded-lg border border-[#003087]/20">
                      <ShieldCheck className="w-5 h-5 text-[#003087] shrink-0" />
                      <div>
                        <p className="text-sm font-medium text-[#003087]">Two-factor authentication required</p>
                        <p className="text-xs text-muted-foreground mt-0.5">
                          Enter the 6-digit code from your authenticator app.
                        </p>
                      </div>
                    </div>
                    <div>
                      <Label htmlFor="totp" className="text-sm font-medium text-gray-700">
                        Authentication Code
                      </Label>
                      <div className="mt-1">
                        <Input
                          id="totp"
                          type="text"
                          inputMode="numeric"
                          maxLength={6}
                          value={totpCode}
                          onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ''))}
                          placeholder="000000"
                          className="h-11 text-center text-2xl font-mono tracking-widest"
                          autoFocus
                          disabled={isLoading}
                        />
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setNeeds2FA(false);
                        resetMessages();
                      }}
                      className="text-xs text-[#003087] hover:underline"
                    >
                      Back to login
                    </button>
                  </div>
                )}

                <Button
                  type="submit"
                  className="w-full h-11 bg-[#003087] hover:bg-[#003087]/90 text-white"
                  disabled={isLoading || (needs2FA && totpCode.length !== 6)}
                >
                  {isLoading ? (
                    <div className="flex items-center gap-2">
                      <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                      Authenticating...
                    </div>
                  ) : needs2FA ? (
                    'Verify Code'
                  ) : (
                    'Sign In'
                  )}
                </Button>
              </form>
            )}
          </div>

          <p className="text-center text-xs text-muted-foreground mt-6">
            Secure Authentication - Air-Gapped Infrastructure
          </p>
        </div>
      </div>
    </div>
  );
};
