import { useState, useEffect } from 'react';
import { useAuth } from '../../../contexts/AuthContext';
import { useSocket } from '../../../contexts/SocketContext';
import type { SocketNotification } from '../../../contexts/SocketContext';
import { OnboardingWizard } from '../onboarding/OnboardingWizard';
import { TopNavigation } from './TopNavigation';
import { LeftColumn } from './LeftColumn';
import { CenterColumn } from './CenterColumn';
import { RightColumn } from './RightColumn';
import { AIChatInterface } from './AIChatInterface';
import { CheckCircle2, AlertTriangle, X } from 'lucide-react';

// Auto-dismiss after 6 seconds
const TOAST_TTL = 6000;

export function DashboardLayout() {
  const { user, completeOnboarding } = useAuth();
  const { notifications, dismissNotification } = useSocket();
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [activeNav, setActiveNav] = useState('dashboard');

  // Auto-dismiss toasts
  useEffect(() => {
    if (notifications.length === 0) return;
    const newest = notifications[0];
    const timer = setTimeout(() => dismissNotification(newest.id), TOAST_TTL);
    return () => clearTimeout(timer);
  }, [notifications, dismissNotification]);

  const needsOnboarding = user && !user.hasCompletedOnboarding;

  const userData = user ? {
    name: `${user.firstName} ${user.lastName}`,
    role: user.role.replace('_', ' ').split(' ').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' '),
    avatar: user.avatar || '',
  } : {
    name: 'Guest',
    role: 'User',
    avatar: '',
  };

  const handleOnboardingComplete = async (data: any) => {
    await completeOnboarding(data);
  };

  if (needsOnboarding) {
    return <OnboardingWizard onComplete={handleOnboardingComplete} />;
  }

  return (
    <div className="min-h-screen w-full bg-background">
      <TopNavigation
        userData={userData}
        user={user}
        activeNav={activeNav}
        setActiveNav={setActiveNav}
      />

      <main className="max-w-[1920px] mx-auto px-6 py-6 mt-16">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-3">
            <LeftColumn user={user} setActiveNav={setActiveNav} onOpenChat={() => setIsChatOpen(true)} />
          </div>
          <div className="lg:col-span-7">
            <CenterColumn userData={userData} user={user} activeNav={activeNav} setActiveNav={setActiveNav} />
          </div>
          <div className="lg:col-span-2">
            <RightColumn user={user} setActiveNav={setActiveNav} onOpenChat={() => setIsChatOpen(true)} />
          </div>
        </div>
      </main>

      <AIChatInterface isOpen={isChatOpen} onToggle={() => setIsChatOpen(!isChatOpen)} />

      {/* WebSocket toast notifications */}
      <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 w-80">
        {notifications.slice(0, 4).map((n: SocketNotification) => (
          <div
            key={n.id}
            className={`flex items-start gap-3 p-4 rounded-xl shadow-lg border backdrop-blur-sm animate-in slide-in-from-right-4 duration-300 ${
              n.success
                ? 'bg-white border-[#00A651]/30 text-foreground'
                : 'bg-white border-[#E31E24]/30 text-foreground'
            }`}
          >
            {n.success
              ? <CheckCircle2 className="w-5 h-5 text-[#00A651] flex-shrink-0 mt-0.5" />
              : <AlertTriangle className="w-5 h-5 text-[#E31E24] flex-shrink-0 mt-0.5" />
            }
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold leading-tight">{n.title}</p>
              <p className="text-xs text-muted-foreground mt-0.5 leading-snug">{n.message}</p>
            </div>
            <button onClick={() => dismissNotification(n.id)} className="text-muted-foreground hover:text-foreground flex-shrink-0">
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
