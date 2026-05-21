import { Button } from '../../ui/button';
import { Input } from '../../ui/input';
import { Label } from '../../ui/label';
import { Badge } from '../../ui/badge';
import { Checkbox } from '../../ui/checkbox';
import { Upload, Plus, X, FileText, Loader2 } from 'lucide-react';
import { useState, useRef } from 'react';
import { api } from '../../../../services';

interface QualificationsStepProps {
  data: any;
  onChange: (data: any) => void;
}

const certifications = [
  'CISA (Certified Information Systems Auditor)',
  'ISO 27001 Lead Auditor',
  'ISO 22301 Lead Auditor',
  'ISO 9001 Lead Auditor',
  'ISO 37001 Anti-Bribery Lead Auditor',
  'CISSP (Certified Information Systems Security Professional)',
  'CRISC (Certified in Risk and Information Systems Control)',
  'CGEIT (Certified in Governance of Enterprise IT)',
  'ISO 27701 Privacy Lead Implementer',
  'ISO 31000 Risk Management',
  'PCI DSS Qualified Security Assessor (QSA)',
  'SOC 2 Auditor',
];

const skills = [
  'IT Audit',
  'Financial Audit',
  'Operational Risk',
  'Compliance',
  'Fraud Detection',
  'Data Analytics',
  'Process Improvement',
  'Internal Controls',
  'Risk Assessment',
  'Regulatory Reporting',
];

export function QualificationsStep({ data, onChange }: QualificationsStepProps) {
  const [selectedCerts, setSelectedCerts] = useState<string[]>(data.certifications || []);
  const [selectedSkills, setSelectedSkills] = useState<string[]>(data.skills || []);
  const [customSkill, setCustomSkill] = useState<string>('');
  const [cvFile, setCvFile] = useState<File | null>(data.cvFile || null);
  const [cvUrl, setCvUrl] = useState<string>(data.cvUrl || '');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const toggleCert = (cert: string) => {
    const newCerts = selectedCerts.includes(cert)
      ? selectedCerts.filter(c => c !== cert)
      : [...selectedCerts, cert];
    setSelectedCerts(newCerts);
    onChange({ certifications: newCerts });
  };

  const toggleSkill = (skill: string) => {
    const newSkills = selectedSkills.includes(skill)
      ? selectedSkills.filter(s => s !== skill)
      : [...selectedSkills, skill];
    setSelectedSkills(newSkills);
    onChange({ skills: newSkills });
  };

  const addCustomSkill = () => {
    if (customSkill.trim() && !selectedSkills.includes(customSkill.trim())) {
      const newSkills = [...selectedSkills, customSkill.trim()];
      setSelectedSkills(newSkills);
      onChange({ skills: newSkills });
      setCustomSkill('');
    }
  };

  const removeSkill = (skill: string) => {
    const newSkills = selectedSkills.filter(s => s !== skill);
    setSelectedSkills(newSkills);
    onChange({ skills: newSkills });
  };

  const handleCvSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const allowedTypes = ['application/pdf', 'application/msword', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
    if (!allowedTypes.includes(file.type)) {
      setUploadError('Please upload a PDF or Word document');
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setUploadError('File must be less than 10MB');
      return;
    }

    setCvFile(file);
    setUploadError(null);
  };

  const handleCvUpload = async () => {
    if (!cvFile) return;

    setUploading(true);
    setUploadError(null);

    try {
      const result = await api.uploadFile<{ url: string; filename: string }>('/chat/upload', cvFile, {
        category: 'cv',
        source: 'onboarding'
      });

      if (result.error) {
        setUploadError(result.error);
      } else if (result.data?.url) {
        setCvUrl(result.data.url);
        onChange({ cvFile, cvUrl: result.data.url });
      }
    } catch (err) {
      setUploadError('Upload failed. Please try again.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-2xl font-semibold text-[#003087] mb-2">Qualifications & Certifications</h3>
        <p className="text-sm text-muted-foreground">Share your professional credentials</p>
      </div>

      {/* CV Upload */}
      <div className="space-y-2">
        <Label>Upload CV/Resume</Label>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.doc,.docx"
          onChange={handleCvSelect}
          className="hidden"
        />
        <div
          className="border-2 border-dashed border-gray-300 rounded-lg p-6 hover:border-[#003087] transition-colors cursor-pointer group"
          onClick={() => fileInputRef.current?.click()}
        >
          <div className="flex flex-col items-center text-center">
            <div className="w-12 h-12 rounded-full bg-gray-100 group-hover:bg-[#003087]/10 flex items-center justify-center mb-3 transition-colors">
              {cvFile ? (
                <FileText className="w-6 h-6 text-[#003087]" />
              ) : (
                <Upload className="w-6 h-6 text-muted-foreground group-hover:text-[#003087] transition-colors" />
              )}
            </div>
            {cvFile ? (
              <div className="text-center">
                <p className="text-sm font-medium text-foreground mb-1">{cvFile.name}</p>
                <p className="text-xs text-muted-foreground">{(cvFile.size / 1024 / 1024).toFixed(2)} MB</p>
              </div>
            ) : (
              <>
                <p className="text-sm font-medium text-foreground mb-1">
                  Drop your CV here or click to browse
                </p>
                <p className="text-xs text-muted-foreground">
                  Supported formats: PDF, DOC, DOCX (Max 10MB)
                </p>
              </>
            )}
          </div>
        </div>

        {uploadError && (
          <p className="text-sm text-red-500">{uploadError}</p>
        )}

        {cvFile && !cvUrl && (
          <Button
            onClick={handleCvUpload}
            disabled={uploading}
            className="w-full mt-2"
          >
            {uploading ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                Uploading...
              </>
            ) : (
              <>
                <Upload className="w-4 h-4 mr-2" />
                Upload CV
              </>
            )}
          </Button>
        )}

        {cvUrl && (
          <div className="flex items-center gap-2 p-3 bg-green-50 border border-green-200 rounded-lg">
            <FileText className="w-5 h-5 text-green-600" />
            <span className="text-sm text-green-700">CV uploaded successfully</span>
          </div>
        )}
      </div>

      {/* Certifications */}
      <div className="space-y-3">
        <Label>Professional Certifications</Label>
        <div className="grid grid-cols-2 gap-3">
          {certifications.map((cert) => (
            <div
              key={cert}
              className={`flex items-center space-x-2 p-3 rounded-lg border transition-all cursor-pointer ${
                selectedCerts.includes(cert)
                  ? 'border-[#003087] bg-[#003087]/5'
                  : 'border-gray-200 hover:border-gray-300'
              }`}
              onClick={() => toggleCert(cert)}
            >
              <Checkbox
                checked={selectedCerts.includes(cert)}
                onCheckedChange={() => toggleCert(cert)}
              />
              <span className="text-sm flex-1">{cert}</span>
            </div>
          ))}
        </div>
        <Button variant="outline" size="sm" className="w-full mt-2">
          <Plus className="w-4 h-4 mr-2" />
          Add Custom Certification
        </Button>
      </div>

      {/* Specialized Skills */}
      <div className="space-y-3">
        <Label>Specialized Skills</Label>
        <p className="text-xs text-muted-foreground">Select from common skills or add your own</p>

        <div className="flex flex-wrap gap-2">
          {skills.map((skill) => (
            <Badge
              key={skill}
              variant={selectedSkills.includes(skill) ? 'default' : 'outline'}
              className={`cursor-pointer transition-all ${
                selectedSkills.includes(skill)
                  ? 'bg-[#003087] hover:bg-[#003087]/90'
                  : 'hover:border-[#003087]'
              }`}
              onClick={() => toggleSkill(skill)}
            >
              {skill}
              {selectedSkills.includes(skill) && (
                <X className="w-3 h-3 ml-1" />
              )}
            </Badge>
          ))}
        </div>

        <div className="flex gap-2">
          <Input
            placeholder="Add a custom skill..."
            value={customSkill}
            onChange={(e) => setCustomSkill(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && addCustomSkill()}
            className="flex-1"
          />
          <Button
            type="button"
            onClick={addCustomSkill}
            disabled={!customSkill.trim()}
            className="bg-[#003087] hover:bg-[#003087]/90"
          >
            <Plus className="w-4 h-4" />
          </Button>
        </div>

        {selectedSkills.length > 0 && (
          <div className="mt-4 p-4 bg-gray-50 rounded-lg">
            <p className="text-xs font-medium text-muted-foreground mb-2">Your Selected Skills ({selectedSkills.length})</p>
            <div className="flex flex-wrap gap-2">
              {selectedSkills.map((skill) => (
                <Badge
                  key={skill}
                  className="bg-[#003087] hover:bg-[#003087]/90 cursor-pointer"
                  onClick={() => removeSkill(skill)}
                >
                  {skill}
                  <X className="w-3 h-3 ml-1" />
                </Badge>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
