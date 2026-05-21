import { Label } from '../../ui/label';
import { RadioGroup, RadioGroupItem } from '../../ui/radio-group';
import { Switch } from '../../ui/switch';
import { Checkbox } from '../../ui/checkbox';
import { CheckCircle2, Shield, FileText } from 'lucide-react';

interface PreferencesStepProps {
  data: any;
  onChange: (data: any) => void;
}

export function PreferencesStep({ }: PreferencesStepProps) {
  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-2xl font-semibold text-[#003087] mb-2">Preferences & Confirmation</h3>
        <p className="text-sm text-muted-foreground">Customize your AURA experience</p>
      </div>

      {/* AI Assistant Personality */}
      <div className="space-y-3">
        <Label>AI Assistant Personality</Label>
        <RadioGroup defaultValue="professional" className="grid grid-cols-3 gap-3">
          <div className="flex flex-col items-center p-3 border rounded-lg hover:border-[#003087] transition-colors cursor-pointer border-[#003087] bg-[#003087]/5">
            <RadioGroupItem value="professional" id="professional" className="mb-2" />
            <Label htmlFor="professional" className="text-center cursor-pointer">
              <span className="font-medium text-sm">Professional</span>
              <p className="text-xs text-muted-foreground mt-1">Formal and precise</p>
            </Label>
          </div>
          <div className="flex flex-col items-center p-3 border rounded-lg hover:border-[#003087] transition-colors cursor-pointer">
            <RadioGroupItem value="conversational" id="conversational" className="mb-2" />
            <Label htmlFor="conversational" className="text-center cursor-pointer">
              <span className="font-medium text-sm">Conversational</span>
              <p className="text-xs text-muted-foreground mt-1">Friendly and casual</p>
            </Label>
          </div>
          <div className="flex flex-col items-center p-3 border rounded-lg hover:border-[#003087] transition-colors cursor-pointer">
            <RadioGroupItem value="technical" id="technical" className="mb-2" />
            <Label htmlFor="technical" className="text-center cursor-pointer">
              <span className="font-medium text-sm">Technical</span>
              <p className="text-xs text-muted-foreground mt-1">Detailed and analytical</p>
            </Label>
          </div>
        </RadioGroup>
      </div>

      {/* Notification Settings */}
      <div className="space-y-3">
        <Label>Notification Preferences</Label>
        <div className="space-y-3">
          {[
            { id: 'email', label: 'Email Notifications', desc: 'Receive updates via email' },
            { id: 'push', label: 'Push Notifications', desc: 'Browser push notifications for urgent items' },
            { id: 'digest', label: 'Daily Digest', desc: 'Summary of activities sent every morning' },
            { id: 'team', label: 'Team Updates', desc: 'Notifications when team members complete tasks' },
          ].map((setting) => (
            <div key={setting.id} className="flex items-center justify-between p-3 border rounded-lg">
              <div className="flex-1">
                <p className="font-medium text-sm">{setting.label}</p>
                <p className="text-xs text-muted-foreground">{setting.desc}</p>
              </div>
              <Switch defaultChecked={setting.id === 'email' || setting.id === 'digest'} />
            </div>
          ))}
        </div>
      </div>

      {/* Data Privacy & Terms */}
      <div className="space-y-4 pt-4 border-t border-gray-200">
        <div className="flex items-start space-x-3 p-4 bg-blue-50 border border-blue-200 rounded-lg">
          <Shield className="w-5 h-5 text-[#003087] mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <p className="text-sm font-medium text-[#003087] mb-1">Data Privacy Acknowledgment</p>
            <p className="text-xs text-muted-foreground mb-3">
              Your data is encrypted and stored in our air-gapped secure environment. We comply with all banking regulations and data protection standards.
            </p>
            <label className="flex items-start space-x-2 cursor-pointer">
              <Checkbox id="privacy" />
              <span className="text-xs">
                I acknowledge that I have read and understand the{' '}
                <a href="#" className="text-[#003087] underline">Data Privacy Policy</a>
              </span>
            </label>
          </div>
        </div>

        <div className="flex items-start space-x-3 p-4 bg-amber-50 border border-amber-200 rounded-lg">
          <FileText className="w-5 h-5 text-amber-700 mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <p className="text-sm font-medium text-amber-900 mb-1">Terms of Service</p>
            <p className="text-xs text-muted-foreground mb-3">
              By using AURA, you agree to follow our security protocols and audit standards.
            </p>
            <label className="flex items-start space-x-2 cursor-pointer">
              <Checkbox id="terms" />
              <span className="text-xs">
                I accept the{' '}
                <a href="#" className="text-[#003087] underline">Terms of Service</a>
                {' '}and{' '}
                <a href="#" className="text-[#003087] underline">User Agreement</a>
              </span>
            </label>
          </div>
        </div>
      </div>

      {/* Completion Message */}
      <div className="text-center p-6 bg-gradient-to-br from-[#003087]/5 to-[#00A651]/5 rounded-lg border border-[#003087]/20">
        <CheckCircle2 className="w-12 h-12 text-[#00A651] mx-auto mb-3" />
        <h4 className="font-semibold text-lg text-[#003087] mb-2">You're All Set!</h4>
        <p className="text-sm text-muted-foreground">
          Click "Complete Setup" to enter your personalized AURA dashboard and start your audit journey.
        </p>
      </div>
    </div>
  );
}
