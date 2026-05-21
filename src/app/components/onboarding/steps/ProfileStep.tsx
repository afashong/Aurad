import { Input } from '../../ui/input';
import { Label } from '../../ui/label';
import { Textarea } from '../../ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../ui/select';
import { Upload, User } from 'lucide-react';
import { useRef } from 'react';

interface ProfileStepProps {
  data: any;
  onChange: (data: any) => void;
}

export function ProfileStep({ data, onChange }: ProfileStepProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleAvatarChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      alert('Please select an image file');
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      alert('Image must be less than 5MB');
      return;
    }

    const reader = new FileReader();
    reader.onloadend = () => {
      onChange({ avatar: reader.result as string });
    };
    reader.readAsDataURL(file);
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-2xl font-semibold text-[#003087] mb-2">Profile Information</h3>
        <p className="text-sm text-muted-foreground">Let's start with your basic information</p>
      </div>

      {/* Profile Photo Upload */}
      <div className="flex justify-center mb-6">
        <div className="relative">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handleAvatarChange}
            className="hidden"
          />
          <div
            className="w-24 h-24 rounded-full border-2 border-dashed border-[#003087]/30 bg-gray-50 flex items-center justify-center hover:bg-gray-100 transition-colors cursor-pointer group overflow-hidden"
            onClick={() => fileInputRef.current?.click()}
          >
            {data.avatar ? (
              <img src={data.avatar} alt="Profile" className="w-full h-full object-cover" />
            ) : (
              <User className="w-8 h-8 text-muted-foreground group-hover:text-[#003087] transition-colors" />
            )}
          </div>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="absolute bottom-0 right-0 w-8 h-8 rounded-full bg-[#003087] text-white flex items-center justify-center hover:bg-[#003087]/90 transition-colors"
          >
            <Upload className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label htmlFor="name">Full Name</Label>
          <Input
            id="name"
            value={data.name}
            onChange={(e) => onChange({ name: e.target.value })}
            placeholder="Michael Yorke"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="employeeId">Employee ID</Label>
          <Input
            id="employeeId"
            value={data.employeeId}
            readOnly
            className="bg-gray-50"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label htmlFor="department">Department/Division</Label>
          <Select onValueChange={(value) => onChange({ department: value })}>
            <SelectTrigger id="department">
              <SelectValue placeholder="Select department" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="internal-audit">Internal Audit</SelectItem>
              <SelectItem value="risk-management">Risk Management</SelectItem>
              <SelectItem value="compliance">Compliance</SelectItem>
              <SelectItem value="operations">Operations</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-2">
          <Label htmlFor="role">Primary Role</Label>
          <Select onValueChange={(value) => onChange({ role: value })}>
            <SelectTrigger id="role">
              <SelectValue placeholder="Select role" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="audit-manager">Audit Manager</SelectItem>
              <SelectItem value="senior-auditor">Senior Auditor</SelectItem>
              <SelectItem value="junior-auditor">Junior Auditor</SelectItem>
              <SelectItem value="specialist">Specialist</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="experience">Years of Experience</Label>
        <Input
          id="experience"
          type="number"
          value={data.experience}
          onChange={(e) => onChange({ experience: e.target.value })}
          placeholder="5"
          min="0"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="bio">Professional Bio</Label>
        <Textarea
          id="bio"
          value={data.bio}
          onChange={(e) => onChange({ bio: e.target.value })}
          placeholder="Tell us about your professional background and expertise..."
          rows={4}
          maxLength={500}
          className="resize-none"
        />
        <p className="text-xs text-muted-foreground text-right">
          {data.bio?.length || 0}/500 characters
        </p>
      </div>
    </div>
  );
}
