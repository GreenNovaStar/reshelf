import type { Mode } from '../../api'

export const SETTINGS_KEY = 'reshelf.newRun'

export const MODES: Mode[] = ['link', 'copy', 'rename']

export const DEFAULT_SETTINGS = {
  source: '',
  dest: '',
  preset: 'plex',
  mode: 'link' as Mode,
  pattern: '',
  regex: false,
}

export type NewRunSettings = typeof DEFAULT_SETTINGS

export function validSettings(settings: NewRunSettings): NewRunSettings {
  return MODES.includes(settings.mode) ? settings : { ...settings, mode: 'link' }
}

export const MODE_HINTS: Record<Mode, string> = {
  link: 'Hardlinks: originals stay put, no extra space. Same drive only.',
  copy: 'Full copies: works across drives, uses double the space.',
  rename: 'Moves your original files into the library.',
}

/** What's still missing before a preview can be shown, or null when ready. */
export function missingInput(settings: NewRunSettings): string | null {
  if (!settings.source.trim() || !settings.dest.trim()) {
    return 'Choose the folder with your files and a library folder to see a preview.'
  }
  if (!settings.pattern.trim()) return 'Type a pattern to see a preview.'
  return null
}

const PRESET_LABELS: Record<string, string> = {
  plex: 'Plex',
  jellyfin: 'Jellyfin / Emby',
  kodi: 'Kodi',
}

export function presetLabel(name: string): string {
  return PRESET_LABELS[name] ?? name
}
