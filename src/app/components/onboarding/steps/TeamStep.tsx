import { Label } from '../../ui/label';
import { Calendar } from 'lucide-react';
import { useState } from 'react';

interface TeamStepProps {
  data: any;
  onChange: (data: any) => void;
}

export function TeamStep({ data, onChange }: TeamStepProps) {
  const [remoteDays, setRemoteDays] = useState<string[]>(data.remoteDays || []);

  const toggleRemoteDay = (day: string) => {
    let newRemoteDays: string[];
    if (remoteDays.includes(day)) {
      newRemoteDays = remoteDays.filter(d => d !== day);
    } else if (remoteDays.length < 2) {
      newRemoteDays = [...remoteDays, day];
    } else {
      return;
    }
    setRemoteDays(newRemoteDays);
    onChange({ remoteDays: newRemoteDays });
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-2xl font-semibold text-[#003087] mb-2">Team Integration</h3>
        <p className="text-sm text-muted-foreground">Set your working preferences</p>
      </div>

      <div className="space-y-3">
        <Label className="flex items-center gap-2">
          <Calendar className="w-4 h-4" />
          Remote Work Days
        </Label>
        <div className="p-4 bg-white border border-gray-200 rounded-lg">
          <Label className="text-sm mb-2 block">Select Your Remote Work Days</Label>
          <div className="grid grid-cols-5 gap-2">
            {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'].map((day) => (
              <button
                key={day}
                onClick={() => toggleRemoteDay(day)}
                className={`px-3 py-2 text-sm border rounded-md transition-all ${
                  remoteDays.includes(day)
                    ? 'border-[#003087] bg-[#003087] text-white'
                    : 'border-gray-200 hover:border-[#003087] hover:bg-[#003087]/5'
                }`}
              >
                {day.slice(0, 3)}
              </button>
            ))}
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            {remoteDays.length === 0 && 'Select up to 2 days per week for remote work'}
            {remoteDays.length === 1 && 'Select 1 more day for remote work'}
            {remoteDays.length === 2 && `Selected: ${remoteDays.join(', ')}`}
          </p>
        </div>
      </div>
    </div>
  );
}
