/**
 * MeetingMinutes Component
 * Handles meeting transcription, audio upload, and minutes display
 */
import { useState, useRef } from 'react';
import { 
  Mic, Upload, FileAudio, Play, Pause, Loader2, Save, 
  AlertCircle, CheckCircle2 
} from 'lucide-react';
import { Button } from '../ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Textarea } from '../ui/textarea';
import { Badge } from '../ui/badge';
import { Alert, AlertDescription, AlertTitle } from '../ui/alert';
import { meetingService, type Meeting, type MeetingType } from '../../../services/meeting.service';
import { useToast } from '../../../hooks/use-toast';

interface MeetingMinutesProps {
  auditId: string;
  meetings: Meeting[];
  onMeetingUpdated?: () => void;
}

export function MeetingMinutes({ auditId, meetings, onMeetingUpdated }: MeetingMinutesProps) {
  const [selectedMeeting, setSelectedMeeting] = useState<Meeting | null>(null);
  const [minutes, setMinutes] = useState('');
  const [transcribing, setTranscribing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();

  const handleFileSelect = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file || !selectedMeeting) return;

    setUploading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('audio', file);

      const response = await fetch(
        `/api/v1/meetings/${selectedMeeting.id}/transcribe`,
        {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${localStorage.getItem('token')}`,
          },
          body: formData,
        }
      );

      const data = await response.json();

      if (data.success) {
        setMinutes(data.transcription);
        toast({
          title: 'Transcription complete',
          description: `Transcribed ${Math.round(data.duration)}s of audio`,
        });
        onMeetingUpdated?.();
      } else {
        setError(data.error || 'Transcription failed');
      }
    } catch (err) {
      setError('Failed to upload audio file');
    } finally {
      setUploading(false);
    }
  };

  const handleSaveMinutes = async () => {
    if (!selectedMeeting) return;

    try {
      await meetingService.updateMeeting(selectedMeeting.id, {
        minutes,
      });
      toast({
        title: 'Minutes saved',
        description: 'Meeting minutes have been updated',
      });
      onMeetingUpdated?.();
    } catch (err) {
      toast({
        title: 'Error',
        description: 'Failed to save minutes',
        variant: 'destructive',
      });
    }
  };

  const meetingTypeLabels: Record<MeetingType, string> = {
    pre_scoping: 'Pre-Scoping',
    kickoff: 'Kickoff',
    comments_discussion: 'Comments Discussion',
    closeout: 'Closeout',
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileAudio className="w-5 h-5" />
            Meeting Minutes
          </CardTitle>
          <CardDescription>
            Upload audio recordings or manually enter meeting minutes
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Meeting Selection */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Select Meeting</label>
            <select
              className="w-full p-2 border rounded-md"
              value={selectedMeeting?.id || ''}
              onChange={(e) => {
                const meeting = meetings.find((m) => m.id === e.target.value);
                setSelectedMeeting(meeting || null);
                setMinutes(meeting?.minutes || '');
              }}
            >
              <option value="">-- Select a meeting --</option>
              {meetings.map((meeting) => (
                <option key={meeting.id} value={meeting.id}>
                  {meetingTypeLabels[meeting.meetingType as MeetingType] || meeting.meetingType}: {meeting.title}
                </option>
              ))}
            </select>
          </div>

          {selectedMeeting && (
            <>
              {/* Audio Upload */}
              <div className="border-2 border-dashed rounded-lg p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Mic className="w-4 h-4 text-muted-foreground" />
                    <span className="text-sm font-medium">Audio Transcription</span>
                  </div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="audio/*"
                    className="hidden"
                    onChange={handleFileSelect}
                  />
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                  >
                    {uploading ? (
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    ) : (
                      <Upload className="w-4 h-4 mr-2" />
                    )}
                    Upload Audio
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">
                  Supported formats: MP3, WAV, M4A, FLAC
                </p>
              </div>

              {/* Minutes Editor */}
              <div className="space-y-2">
                <label className="text-sm font-medium">Meeting Minutes</label>
                <Textarea
                  value={minutes}
                  onChange={(e) => setMinutes(e.target.value)}
                  placeholder="Enter meeting minutes or transcription..."
                  className="min-h-[200px]"
                />
              </div>

              {/* Save Button */}
              <div className="flex justify-end">
                <Button onClick={handleSaveMinutes} disabled={!minutes.trim()}>
                  <Save className="w-4 h-4 mr-2" />
                  Save Minutes
                </Button>
              </div>
            </>
          )}

          {/* Error Alert */}
          {error && (
            <Alert variant="destructive">
              <AlertCircle className="h-4 w-4" />
              <AlertTitle>Error</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default MeetingMinutes;