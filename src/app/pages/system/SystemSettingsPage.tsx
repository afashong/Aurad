import { Settings, Server, Database, Cpu, Users, Shield, Bell, Globe } from 'lucide-react';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { useState } from 'react';

export const SystemSettingsPage = () => {
  const [activeTab, setActiveTab] = useState('general');

  const tabs = [
    { id: 'general', label: 'General', icon: Settings },
    { id: 'security', label: 'Security', icon: Shield },
    { id: 'integrations', label: 'Integrations', icon: Globe },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'infrastructure', label: 'Infrastructure', icon: Server },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 p-6">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-12 h-12 rounded-xl bg-[#003087]/10 flex items-center justify-center">
            <Settings className="w-6 h-6 text-[#003087]" />
          </div>
          <div>
            <h1 className="text-3xl font-bold text-[#003087]">System Settings</h1>
            <p className="text-sm text-muted-foreground">Super Admin only - Configure system-wide settings</p>
          </div>
        </div>
        <div className="flex items-center gap-2 mt-4">
          <Badge className="bg-[#E31E24]">Super Admin Only</Badge>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 mb-6 border-b border-gray-200">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 py-3 border-b-2 transition-all ${
              activeTab === tab.id
                ? 'border-[#003087] text-[#003087] font-semibold'
                : 'border-transparent text-muted-foreground hover:text-[#003087]'
            }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* General Settings */}
      {activeTab === 'general' && (
        <div className="space-y-6">
          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Application Settings</h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Application Name</label>
                <input
                  type="text"
                  value="AURA"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Organization</label>
                <input
                  type="text"
                  value="Ecobank Group"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Timezone</label>
                <select className="w-full px-4 py-2 border border-gray-300 rounded-lg">
                  <option>Africa/Accra (GMT)</option>
                  <option>Africa/Lagos (WAT)</option>
                  <option>UTC</option>
                </select>
              </div>
            </div>
            <div className="mt-6">
              <Button className="bg-[#003087] text-white">Save Changes</Button>
            </div>
          </div>

          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Audit Settings</h3>
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Auto-assign audits</p>
                  <p className="text-sm text-muted-foreground">Automatically assign new audits based on workload</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" defaultChecked />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Require approval for reports</p>
                  <p className="text-sm text-muted-foreground">All reports must be approved by Audit Head</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" defaultChecked />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Security Settings */}
      {activeTab === 'security' && (
        <div className="space-y-6">
          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Authentication</h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Active Directory Server</label>
                <input
                  type="text"
                  value="ldap://ecobank-dc.internal"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                  readOnly
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Session Timeout (minutes)</label>
                <input
                  type="number"
                  value="480"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                />
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Two-Factor Authentication</p>
                  <p className="text-sm text-muted-foreground">Require 2FA for all users</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
            </div>
            <div className="mt-6">
              <Button className="bg-[#003087] text-white">Update Security Settings</Button>
            </div>
          </div>

          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Access Control</h3>
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Restrict HR Audits</p>
                  <p className="text-sm text-muted-foreground">Only Audit Heads and Super Admins can access</p>
                </div>
                <Badge className="bg-[#00A651]">Enabled</Badge>
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Restrict Finance Audits</p>
                  <p className="text-sm text-muted-foreground">Only Audit Heads and Super Admins can access</p>
                </div>
                <Badge className="bg-[#00A651]">Enabled</Badge>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Integrations */}
      {activeTab === 'integrations' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-6">
            {/* ADERM Integration */}
            <div className="p-6 bg-white border border-gray-200 rounded-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-[#003087]">ADERM</h3>
                <Badge className="bg-[#00A651]">Connected</Badge>
              </div>
              <p className="text-sm text-muted-foreground mb-4">Audit Document & Evidence Repository Management</p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">URL:</span>
                  <span className="font-medium">http://aderm.internal</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Last Sync:</span>
                  <span className="font-medium">2 mins ago</span>
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <Button variant="outline" size="sm" className="border-[#003087] text-[#003087]">Configure</Button>
                <Button variant="outline" size="sm">Test Connection</Button>
              </div>
            </div>

            {/* PreRat Integration */}
            <div className="p-6 bg-white border border-gray-200 rounded-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-[#003087]">PreRat</h3>
                <Badge className="bg-[#00A651]">Connected</Badge>
              </div>
              <p className="text-sm text-muted-foreground mb-4">Pre-Risk Assessment Tool</p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">URL:</span>
                  <span className="font-medium">http://prerat.internal</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Last Sync:</span>
                  <span className="font-medium">5 mins ago</span>
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <Button variant="outline" size="sm" className="border-[#003087] text-[#003087]">Configure</Button>
                <Button variant="outline" size="sm">Test Connection</Button>
              </div>
            </div>

            {/* ARat Integration */}
            <div className="p-6 bg-white border border-gray-200 rounded-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-[#003087]">ARat</h3>
                <Badge className="bg-[#00A651]">Connected</Badge>
              </div>
              <p className="text-sm text-muted-foreground mb-4">Audit Risk Assessment Tool</p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">URL:</span>
                  <span className="font-medium">http://arat.internal</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Last Sync:</span>
                  <span className="font-medium">1 min ago</span>
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <Button variant="outline" size="sm" className="border-[#003087] text-[#003087]">Configure</Button>
                <Button variant="outline" size="sm">Test Connection</Button>
              </div>
            </div>

            {/* Forma Integration */}
            <div className="p-6 bg-white border border-gray-200 rounded-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-[#003087]">Forma</h3>
                <Badge className="bg-[#00A651]">Connected</Badge>
              </div>
              <p className="text-sm text-muted-foreground mb-4">Template Filler for ECAP</p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">URL:</span>
                  <span className="font-medium">http://forma.internal</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Last Sync:</span>
                  <span className="font-medium">3 mins ago</span>
                </div>
              </div>
              <div className="mt-4 flex gap-2">
                <Button variant="outline" size="sm" className="border-[#003087] text-[#003087]">Configure</Button>
                <Button variant="outline" size="sm">Test Connection</Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Notifications */}
      {activeTab === 'notifications' && (
        <div className="space-y-6">
          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Email Notifications</h3>
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">New Audit Assignment</p>
                  <p className="text-sm text-muted-foreground">Notify users when assigned to an audit</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" defaultChecked />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Report Approval Required</p>
                  <p className="text-sm text-muted-foreground">Notify Audit Heads when reports need approval</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" defaultChecked />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">System Alerts</p>
                  <p className="text-sm text-muted-foreground">Critical system notifications and errors</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer">
                  <input type="checkbox" className="sr-only peer" defaultChecked />
                  <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-[#003087]/20 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#003087]"></div>
                </label>
              </div>
            </div>
            <div className="mt-6">
              <Button className="bg-[#003087] text-white">Save Notification Settings</Button>
            </div>
          </div>
        </div>
      )}

      {/* Infrastructure */}
      {activeTab === 'infrastructure' && (
        <div className="space-y-6">
          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">LLM Configuration</h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Ollama API URL</label>
                <input
                  type="text"
                  value="http://localhost:11434"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Default Model</label>
                <select className="w-full px-4 py-2 border border-gray-300 rounded-lg">
                  <option>qwen2.5:72b</option>
                  <option>qwen2.5:14b</option>
                  <option>qwen2.5:7b</option>
                </select>
              </div>
            </div>
            <div className="mt-6">
              <Button className="bg-[#003087] text-white">Update Configuration</Button>
            </div>
          </div>

          <div className="p-6 bg-white border border-gray-200 rounded-lg">
            <h3 className="text-xl font-semibold text-[#003087] mb-4">Database Configuration</h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">PostgreSQL Connection</label>
                <input
                  type="text"
                  value="postgresql://localhost:5432/aura_db"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                  readOnly
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-muted-foreground mb-2">Vector DB URL</label>
                <input
                  type="text"
                  value="http://localhost:6333"
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg"
                />
              </div>
            </div>
            <div className="mt-6 flex gap-2">
              <Button className="bg-[#003087] text-white">Test Connections</Button>
              <Button variant="outline">Run Diagnostics</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
