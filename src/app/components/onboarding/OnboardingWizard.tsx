import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Button } from '../ui/button';
import { Progress } from '../ui/progress';
import { Sparkles, User, Award, Users, CheckCircle2 } from 'lucide-react';
import { ProfileStep } from './steps/ProfileStep';
import { QualificationsStep } from './steps/QualificationsStep';
import { TeamStep } from './steps/TeamStep';
import { PreferencesStep } from './steps/PreferencesStep';
import { useAuth } from '../../../contexts/AuthContext';

interface OnboardingWizardProps {
  onComplete: (data: any) => void;
}

const steps = [
  { id: 1, label: 'Profile Setup', icon: User },
  { id: 2, label: 'Qualifications', icon: Award },
  { id: 3, label: 'Team Integration', icon: Users },
  { id: 4, label: 'Complete', icon: CheckCircle2 },
];

export function OnboardingWizard({ onComplete }: OnboardingWizardProps) {
  const { user } = useAuth();
  const [currentStep, setCurrentStep] = useState(1);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const loadSavedDraft = () => {
    const saved = localStorage.getItem('onboarding_draft');
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        return null;
      }
    }
    return null;
  };

  const initialData = {
    name: user ? `${user.firstName} ${user.lastName}` : '',
    employeeId: '',
    department: user?.department || '',
    role: '',
    experience: '',
    bio: '',
    certifications: [],
    skills: [],
    preferences: {},
    remoteDays: [],
  };

  const [formData, setFormData] = useState(() => {
    const saved = loadSavedDraft();
    return saved || initialData;
  });

  const progress = (currentStep / steps.length) * 100;

  const handleNext = () => {
    if (currentStep < steps.length) {
      setCurrentStep(currentStep + 1);
    } else {
      clearDraft();
      onComplete(formData);
    }
  };

  const handleBack = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1);
    }
  };

  const updateFormData = (data: any) => {
    setFormData({ ...formData, ...data });
  };

  const saveDraft = () => {
    localStorage.setItem('onboarding_draft', JSON.stringify(formData));
    setSaveMessage('Draft saved');
    setTimeout(() => setSaveMessage(null), 2000);
  };

  const clearDraft = () => {
    localStorage.removeItem('onboarding_draft');
  };

  return (
    <div className="min-h-screen w-full flex bg-gradient-to-br from-[#003087]/5 via-purple-500/5 to-[#00A651]/5 relative overflow-hidden">
      {/* Floating geometric shapes */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <motion.div
          className="absolute top-20 left-10 w-64 h-64 bg-[#003087]/10 rounded-full blur-3xl"
          animate={{
            y: [0, 30, 0],
            x: [0, 20, 0],
          }}
          transition={{
            duration: 8,
            repeat: Infinity,
            ease: "easeInOut"
          }}
        />
        <motion.div
          className="absolute bottom-20 right-10 w-96 h-96 bg-[#00A651]/10 rounded-full blur-3xl"
          animate={{
            y: [0, -40, 0],
            x: [0, -30, 0],
          }}
          transition={{
            duration: 10,
            repeat: Infinity,
            ease: "easeInOut"
          }}
        />
      </div>

      {/* Header */}
      <div className="absolute top-0 left-0 right-0 z-10 p-8">
        <div className="flex items-center justify-between max-w-7xl mx-auto">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-[#003087] flex items-center justify-center">
              <Sparkles className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#003087]">AURA</h1>
              <p className="text-xs text-muted-foreground">Autonomous Audit Intelligence</p>
            </div>
          </div>
          <div className="px-4 py-2 rounded-lg bg-white/60 backdrop-blur-sm border border-white/30">
            <p className="text-sm text-muted-foreground">Powered by Ecobank</p>
          </div>
        </div>
      </div>

      <div className="flex w-full max-w-7xl mx-auto mt-32 px-8 pb-8 gap-8 relative z-10">
        {/* Left Panel - Welcome Section */}
        <motion.div
          className="w-2/5 flex flex-col justify-center"
          initial={{ opacity: 0, x: -50 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6 }}
        >
          <h2 className="text-4xl font-bold text-[#003087] mb-4">Welcome to AURA</h2>
          <p className="text-xl text-muted-foreground mb-12">Your AI-Powered Audit Command Center</p>

          <div className="space-y-6">
            {[
              { icon: Sparkles, title: 'AI Agents at Your Service', desc: 'Automated workflows powered by intelligent agents' },
              { icon: Users, title: 'Unified Workflow Management', desc: 'Seamlessly collaborate with your team' },
              { icon: Award, title: 'Intelligent Document Processing', desc: 'Smart classification and analysis' },
              { icon: CheckCircle2, title: 'Real-time Collaboration', desc: 'Stay connected with your audit team' },
            ].map((benefit, idx) => (
              <motion.div
                key={idx}
                className="flex items-start gap-4"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.1 + 0.3 }}
              >
                <div className="w-12 h-12 rounded-lg bg-white/60 backdrop-blur-sm border border-white/30 flex items-center justify-center flex-shrink-0">
                  <benefit.icon className="w-6 h-6 text-[#003087]" />
                </div>
                <div>
                  <h3 className="font-semibold text-foreground mb-1">{benefit.title}</h3>
                  <p className="text-sm text-muted-foreground">{benefit.desc}</p>
                </div>
              </motion.div>
            ))}
          </div>
        </motion.div>

        {/* Right Panel - Form */}
        <motion.div
          className="w-3/5"
          initial={{ opacity: 0, x: 50 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6 }}
        >
          {/* Progress Indicator */}
          <div className="mb-8">
            <div className="flex items-center justify-between mb-4">
              {steps.map((step, idx) => (
                <div key={step.id} className="flex items-center flex-1">
                  <div className="flex flex-col items-center">
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center transition-all ${
                        currentStep >= step.id
                          ? 'bg-[#003087] text-white'
                          : 'bg-white/60 backdrop-blur-sm border border-white/30 text-muted-foreground'
                      }`}
                    >
                      <step.icon className="w-5 h-5" />
                    </div>
                    <p className="text-xs mt-2 text-muted-foreground">{step.label}</p>
                  </div>
                  {idx < steps.length - 1 && (
                    <div className="flex-1 h-0.5 bg-white/60 backdrop-blur-sm mx-2 mt-[-24px]">
                      <div
                        className="h-full bg-[#003087] transition-all duration-300"
                        style={{ width: currentStep > step.id ? '100%' : '0%' }}
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
            <Progress value={progress} className="h-2" />
          </div>

          {/* Form Card */}
          <div className="bg-white/70 backdrop-blur-xl border border-white/30 rounded-2xl p-8 shadow-[0_8px_32px_rgba(0,48,135,0.08)]">
            <AnimatePresence mode="wait">
              <motion.div
                key={currentStep}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ duration: 0.3 }}
              >
                {currentStep === 1 && <ProfileStep data={formData} onChange={updateFormData} />}
                {currentStep === 2 && <QualificationsStep data={formData} onChange={updateFormData} />}
                {currentStep === 3 && <TeamStep data={formData} onChange={updateFormData} />}
                {currentStep === 4 && <PreferencesStep data={formData} onChange={updateFormData} />}
              </motion.div>
            </AnimatePresence>

            {/* Navigation Buttons */}
            <div className="flex items-center justify-between mt-8 pt-6 border-t border-gray-200">
              <Button
                variant="outline"
                onClick={handleBack}
                disabled={currentStep === 1}
                className="px-6"
              >
                Back
              </Button>
              <div className="text-sm text-muted-foreground">
                Step {currentStep} of {steps.length}
              </div>
              <Button
                onClick={handleNext}
                className="px-6 bg-[#003087] hover:bg-[#003087]/90"
              >
                {currentStep === steps.length ? 'Complete Setup' : 'Continue'}
              </Button>
            </div>
          </div>

          {/* Save Draft */}
          <motion.div
            className="mt-4 text-center"
            whileHover={{ scale: 1.05 }}
          >
            <Button variant="ghost" onClick={saveDraft} className="text-sm text-muted-foreground">
              {saveMessage || 'Save Draft'}
            </Button>
          </motion.div>
        </motion.div>
      </div>
    </div>
  );
}
