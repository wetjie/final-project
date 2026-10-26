/// Every word the app shows for a server code. Kept in one place so the
/// medical-safety rules can be checked here and in test/labels_test.dart:
/// awareness only, never "normal", never a diagnosis, prediction or risk score.
library;

const notADiagnosis = 'GaitSafe AI points out changes in walking. It does not diagnose, predict or rule out a stroke.';

/// Public FAST advice, as in the backend alert messages (docs/m8-protocol.md).
const fastAdvice =
    'Sudden face drooping, arm weakness or speech difficulty: call 999 at once. GaitSafe AI does not detect these signs.';

const outcomeLabels = {
  'flagged': 'Flagged for a closer look',
  'no_flag_raised': 'No flag raised',
  'not_assessed': 'Not assessed',
};

const outcomeHelp = {
  'flagged':
      'The walking-timing pattern of this walk was flagged by the gait model. Watch whether it happens on other days.',
  'no_flag_raised':
      'The gait model did not flag this walk. This does not mean the walk is normal or that there is no risk.',
  'not_assessed': 'This walk could not be assessed.',
};

/// The full "About these results" text (bottom sheet), so screens can stay short.
const aboutResults =
    'Each walk the camera sends is measured from the video timing and checked by a gait model trained on '
    'research data. A flag means the walking-timing pattern looked more like people after a stroke than '
    'like healthy adults of this age. Other conditions, such as joint pain, give similar patterns, and no '
    'flag never means there is no risk. Alerts follow fixed rules that have not been clinically validated. '
    'By default the server deletes each video once it is analysed and keeps only the results.';

String outcomeLabel(String? code) => outcomeLabels[code] ?? 'Not assessed';

const methodLabels = {'random_forest': 'Gait model (Random Forest)', 'experimental_rules': 'Experimental rules'};

const metricLabels = {
  'cadence': 'Cadence',
  'stride_time': 'Stride time',
  'step_time': 'Step time',
  'stance_pct_left': 'Stance, left foot',
  'stance_pct_right': 'Stance, right foot',
  'swing_time_symmetry_ratio': 'Swing-time symmetry',
  'stance_time_symmetry_ratio': 'Stance-time symmetry',
  'step_time_symmetry_ratio': 'Step-time symmetry',
  'stride_time_variability': 'Stride-time variability',
  'stride_length': 'Stride length',
  'step_width': 'Step width',
  'walking_speed': 'Walking speed',
};

String metricLabel(String name) => metricLabels[name] ?? name.replaceAll('_', ' ');

/// Order on the walk screen and in the trend picker: timing first (what one camera measures), distances last.
const metricOrder = [
  'cadence',
  'stride_time',
  'step_time',
  'stance_pct_left',
  'stance_pct_right',
  'stride_time_variability',
  'stance_time_symmetry_ratio',
  'swing_time_symmetry_ratio',
  'step_time_symmetry_ratio',
  'walking_speed',
  'stride_length',
  'step_width',
];

const unitLabels = {'steps/min': 'steps/min', 's': 's', '%': '%', 'ratio': '', 'm': 'm', 'm/s': 'm/s'};

/// The number alone, with the precision that suits its unit.
String formatNumber(double? v, String? unit) {
  if (v == null) return '—';
  final digits = switch (unit) {
    'steps/min' => 0,
    '%' => 1,
    _ => 2,
  };
  return v.toStringAsFixed(digits);
}

/// The number and its unit.
String formatValue(double? v, String? unit) {
  if (v == null) return '—';
  final u = unitLabels[unit] ?? unit ?? '';
  return u.isEmpty ? formatNumber(v, unit) : '${formatNumber(v, unit)} $u';
}

const measurementLabels = {'measured': 'Measured', 'estimated': 'Estimated', 'unavailable': 'Not available'};

const measurementHelp = {
  'measured': 'Measured from the video timing.',
  'estimated': 'Estimated from assumptions (see the note). One camera cannot measure distances.',
  'unavailable': 'Not available for this walk.',
};

const originLabels = {'device': 'Camera', 'local_video': 'Uploaded video', 'simulated': 'Simulated'};

const viewLabels = {'side': 'Side view', 'front': 'Front view (corridor)'};

/// Shown with every front-view result until the front method is validated (the project rules).
const frontViewNote =
    'Front view is experimental: its timing method has not yet been validated on real recordings against a reference.';

const recordingStatusLabels = {
  'receiving': 'Receiving from camera',
  'queued': 'Waiting for analysis',
  'processing': 'Analysing',
  'done': 'Analysed',
  'failed': 'Analysis failed',
};

const recordingErrorLabels = {
  'engine_unavailable': 'The analysis engine is not available on the server.',
  'analysis_error': 'The analysis stopped with an error.',
  'video_missing': 'The video was no longer on the server.',
  'too_many_attempts': 'The analysis was tried 3 times and did not finish.',
  'upload_incomplete': 'The camera did not finish sending this walk.',
};

const deviceStatusLabels = {'never_seen': 'Not yet seen', 'online': 'Online', 'offline': 'Offline'};

const alertTypeLabels = {
  'gait_pattern_flag': 'Walk flagged',
  'gait_pattern_flag_repeated': 'Flags on several days',
  'gait_change': 'Cadence lower than usual',
  'device_offline': 'Camera offline',
};

const pushStatusLabels = {
  'not_configured': 'In the app only (phone notifications are not set up yet)',
  'muted': 'In the app only (you turned phone notifications off)',
  'pending': 'Phone notification waiting to be sent',
  'sent': 'Phone notification sent',
  'failed': 'Phone notification could not be sent',
};

String baselineStatusLabel(String status, {int days = 0, int needed = 0}) => switch (status) {
  'building_baseline' => 'Building a personal baseline ($days of $needed days)',
  'no_data_today' => 'No usable walks today',
  'too_few_cycles_today' => 'Too few steps today for a reliable value',
  'within_personal_range' => 'Within the usual personal range',
  'changed' => 'Lower than the usual personal range',
  'outside_personal_range_info' => 'Outside the usual personal range (information only)',
  _ => status,
};

/// Short form for list rows.
String baselineShortLabel(String status, {int days = 0, int needed = 0}) => switch (status) {
  'building_baseline' => 'Learning the usual, $days of $needed days',
  'no_data_today' => 'No usable walk today',
  'too_few_cycles_today' => 'Too few steps today',
  'within_personal_range' => 'Within the usual range',
  'changed' => 'Lower than usual',
  'outside_personal_range_info' => 'Outside the usual range (info only)',
  _ => status,
};

const genderLabels = {'female': 'Female', 'male': 'Male', 'other': 'Other'};
