/// Test fixtures with the SHAPE of the backend's JSON (backend/app/models.py `summary` / `to_dict`).
/// The numbers are made-up test values, not measurements or results.
library;

Map<String, dynamic> recordingJson({
  String view = 'side',
  String origin = 'device',
  String outcome = 'no_flag_raised',
  bool qualityPassed = true,
  String status = 'done',
}) => {
  'id': 'rec-1',
  'elderly_id': 'eld-1',
  'origin': origin,
  'status': status,
  'captured_at': '2026-10-23T01:30:00Z',
  'created_at': '2026-10-23T01:30:00Z',
  'finished_at': '2026-10-23T01:31:00Z',
  'camera_vfov_deg': null,
  'quality_passed': qualityPassed,
  'view': view,
  'assessment_outcome': outcome,
  'error': null,
  'video': {
    'original_filename': null,
    'video_format': 'jpeg_burst',
    'stored': false,
    'deleted_at': '2026-10-23T01:31:00Z',
  },
  'analysis': {
    'schema_version': '5',
    'quality': {
      'passed': qualityPassed,
      'view': view,
      'frames_total': 120,
      'frames_with_pose': 118,
      'fps': 15.0,
      'duration_s': 8.0,
      'mean_landmark_visibility': 0.9,
      'issues': qualityPassed
          ? []
          : [
              {'code': 'too_dark', 'message': 'The video is too dark.'},
            ],
    },
    'cycles_detected': 4,
    'metrics': {
      'cadence': {
        'value': 101.0,
        'unit': 'steps/min',
        'status': qualityPassed ? 'measured' : 'unavailable',
        'note': view == 'front' ? 'front view: experimental event detector, not yet validated' : null,
        'interval': null,
      },
      'stride_length': {
        'value': qualityPassed ? 1.0 : null,
        'unit': 'm',
        'status': qualityPassed ? 'estimated' : 'unavailable',
        'note': 'assumes the height entered in the profile',
        'interval': null,
      },
      'step_width': {
        'value': null,
        'unit': 'm',
        'status': 'unavailable',
        'note': 'needs the front view',
        'interval': null,
      },
    },
    'strides': [],
    'warnings': [],
    'engine_versions': {},
    'analysed_at': '2026-10-23T01:31:00Z',
    'assessment': qualityPassed
        ? {
            'method': 'random_forest',
            'outcome': outcome,
            'reasons': ['Test reason one.'],
            'model_version': 'gait_rf_v2',
            'model_score': 0.2,
            'disclaimer': 'Test disclaimer from the server.',
            'assessed_at': '2026-10-23T01:31:00Z',
          }
        : null,
  },
};
