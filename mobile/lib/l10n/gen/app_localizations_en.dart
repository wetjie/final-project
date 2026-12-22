// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get notifications => 'Notifications';

  @override
  String get markAllRead => 'Mark all read';

  @override
  String get noNotificationsYet => 'No notifications yet';

  @override
  String get more => 'More';

  @override
  String get checked => 'Checked';

  @override
  String get unread => 'Unread';

  @override
  String groupAndTime(Object group, Object time) {
    return '$group, $time';
  }

  @override
  String get whatToDo => 'What to do';

  @override
  String get callOrVisitHimAndAsk => 'Call or visit him and ask how he feels.';

  @override
  String get askHimHowHeIsFeeling => 'Ask him how he is feeling today.';

  @override
  String get checkThatTheCameraIsPlugged =>
      'Check that the camera is plugged in and the Wi-Fi is on.';

  @override
  String get nothingToDoWalksAreWatched =>
      'Nothing to do: walks are watched again.';

  @override
  String get nothingToDoThisIsThe =>
      'Nothing to do. This is the day\'s result, for your information.';

  @override
  String get faceDroopingArmWeaknessOrSlurred =>
      'Face drooping, arm weakness or slurred speech: call 999 now.';

  @override
  String get thisIsNotADiagnosisThe =>
      'This is not a diagnosis. The app cannot detect a stroke, and its fall alert can miss falls.';

  @override
  String get youCheckedOnHim => 'You checked on him';

  @override
  String get iCheckedHeSFine => 'I checked, he\'s fine';

  @override
  String get seeTheWalks => 'See the walks';

  @override
  String get getTheCameraBack => 'Get the camera back';

  @override
  String get close => 'Close';

  @override
  String get theVideoWillAppearHereOnce =>
      'The video will appear here once the camera has uploaded the walk, usually within 1-2 minutes.';

  @override
  String get noRecordingBelongsToThisAlert =>
      'No recording belongs to this alert.';

  @override
  String get watchTheWalkToSeeWhether =>
      'Watch the walk to see whether he is all right.';

  @override
  String get watch => 'Watch';

  @override
  String walkAt(Object time) {
    return 'Walk at $time';
  }

  @override
  String get thisRecordingWasDeletedAfter7 =>
      'This recording was deleted after 7 days.';

  @override
  String get alertRecordingsAreOff => 'Alert recordings are off.';

  @override
  String get settings => 'Settings';

  @override
  String recordingOfWalk(Object time) {
    return 'Recording of the $time walk';
  }

  @override
  String get deletedAfter7Days => 'Deleted after 7 days';

  @override
  String timeWalk(Object time) {
    return '$time walk';
  }

  @override
  String get pause => 'Pause';

  @override
  String get play => 'Play';

  @override
  String get placeholderPictureTheRealRecordingPlays =>
      'Placeholder picture. The real recording plays here.';

  @override
  String get sidewaysSway => 'Sideways sway';

  @override
  String get thisWalk => 'This walk';

  @override
  String get swayCheckThisWalk => 'Sway check, this walk';

  @override
  String get hisUsual => 'His usual';

  @override
  String get hisHighestBefore => 'His highest before';

  @override
  String get thisWalkIsFarAboveHis => 'This walk is far above his usual range';

  @override
  String get t1CheckTheCameraHasPower => '1. Check the camera has power.';

  @override
  String get t2CheckTheWiFiAt => '2. Check the Wi-Fi at home is on.';

  @override
  String get t3UnplugTheCameraAndPlug =>
      '3. Unplug the camera and plug it back in.';

  @override
  String get thePictureIsNoLongerKept => 'The picture is no longer kept.';

  @override
  String get pictureWhenTheFallWasSeen => 'Picture when the fall was seen';

  @override
  String lastContactWhen(Object when) {
    return 'Last contact $when';
  }

  @override
  String get lastContactSample => 'Last contact 2 min ago';

  @override
  String get lastContactSample2 => 'Last contact 10:50';

  @override
  String get online => 'Online';

  @override
  String get offline => 'Offline';

  @override
  String get profile => 'Profile';

  @override
  String get edit => 'Edit';

  @override
  String get whoYouLookAfter => 'Who you look after';

  @override
  String get addThePersonYouLookAfter => 'Add the person you look after';

  @override
  String ageYears(Object age) {
    return '$age years';
  }

  @override
  String heightCm(Object height) {
    return '$height cm';
  }

  @override
  String get morePeople => 'More people';

  @override
  String get switchPerson => 'Switch person';

  @override
  String get addAPerson => 'Add a person';

  @override
  String get camera => 'Camera';

  @override
  String get addACamera => 'Add a camera';

  @override
  String get familyWhoGetAlerts => 'Family who get alerts';

  @override
  String get you => 'You';

  @override
  String get invited => 'Invited';

  @override
  String get addAFamilyMember => 'Add a family member';

  @override
  String get alertsLanguagePrivacyAccount =>
      'Alerts, language, privacy, account';

  @override
  String get aboutTheseResults => 'About these results';

  @override
  String get logOut => 'Log out?';

  @override
  String get youWillStopSeeingAlertsOn =>
      'You will stop seeing alerts on this phone.';

  @override
  String get logOut2 => 'Log out';

  @override
  String get editProfile => 'Edit profile';

  @override
  String get yourName => 'Your name';

  @override
  String get fullName => 'Full name';

  @override
  String get email => 'Email';

  @override
  String get phoneOptional => 'Phone (optional)';

  @override
  String get youAreHisOrHer => 'You are his or her';

  @override
  String get chooseOne => 'Choose one';

  @override
  String get save => 'Save';

  @override
  String get saved => 'Saved';

  @override
  String get enterAName => 'Enter a name.';

  @override
  String addedName(Object name) {
    return 'Added $name';
  }

  @override
  String get thisPerson => 'this person';

  @override
  String removeNameQ(Object name) {
    return 'Remove $name?';
  }

  @override
  String removePersonBody(Object name) {
    return 'If other family members also look after $name, only you are removed and they keep everything. If you are the only one, $name and all walks, alerts and cameras are deleted. This cannot be undone.';
  }

  @override
  String get remove => 'Remove';

  @override
  String removedName(Object name) {
    return 'Removed $name';
  }

  @override
  String get name => 'Name';

  @override
  String get eGPapa => 'e.g. Papa';

  @override
  String get age => 'Age';

  @override
  String get eG72 => 'e.g. 72';

  @override
  String get gender => 'Gender';

  @override
  String get choose => 'Choose';

  @override
  String get heightCm2 => 'Height (cm)';

  @override
  String get eG165 => 'e.g. 165';

  @override
  String get heightLetsTheAppEstimateWalking =>
      'Height lets the app estimate walking speed and stride length.';

  @override
  String get add => 'Add';

  @override
  String get removeFromMyFamily => 'Remove from my family';

  @override
  String get theCameraHasNotReportedYet => 'The camera has not reported yet';

  @override
  String get cameraWatchingForWalks => 'Camera: watching for walks';

  @override
  String get cameraNotWatching => 'Camera: not watching';

  @override
  String get waitingForTheCamera => 'Waiting for the camera…';

  @override
  String get theCameraWillFollowWhenIt =>
      'The camera will follow when it is back online';

  @override
  String get bindAgain => 'Bind again?';

  @override
  String get theCameraGetsANewKey =>
      'The camera gets a new key and stops sending walks until it is bound over Bluetooth.';

  @override
  String get continueText => 'Continue';

  @override
  String get status => 'Status';

  @override
  String get lastContact => 'Last contact';

  @override
  String get never => 'Never';

  @override
  String get t2MinAgo => '2 min ago';

  @override
  String get place => 'Place';

  @override
  String get now => 'Now';

  @override
  String get estimatedFromWhenItLastCalled =>
      'Estimated from when it last called';

  @override
  String get watchForWalks => 'Watch for walks';

  @override
  String get bindAgain2 => 'Bind again';

  @override
  String get moveItToANewWi => 'Move it to a new Wi-Fi';

  @override
  String get livePicture => 'Live picture';

  @override
  String get toAimTheCamera => 'To aim the camera';

  @override
  String get cameraViewAngleDegrees => 'Camera view angle (degrees)';

  @override
  String get topToBottomOfThePicture => 'Top to bottom of the picture';

  @override
  String get viewAngleHelp =>
      'With the height, this lets new walks estimate speed and stride length. Measure it: stand D metres away, note the height H that fills the picture; the angle is 2 × atan(H ÷ 2D).';

  @override
  String get saveAngle => 'Save angle';

  @override
  String get enterTheAngleInDegrees => 'Enter the angle in degrees.';

  @override
  String get savedNewWalksWillUseIt => 'Saved. New walks will use it.';

  @override
  String get cameraNotWorking => 'Camera not working?';

  @override
  String get removeCamera => 'Remove camera';

  @override
  String get removeCamera2 => 'Remove camera?';

  @override
  String get newWalksWillNotBeSeen => 'New walks will not be seen.';

  @override
  String get plugTheCameraInNearWhere =>
      'Plug the camera in near where he usually walks, then give it a name.';

  @override
  String get cameraName => 'Camera name';

  @override
  String get eGLivingRoomCamera => 'e.g. Living room camera';

  @override
  String get eGLivingRoom => 'e.g. Living room';

  @override
  String get addCamera => 'Add camera';

  @override
  String get giveTheCameraANameFirst => 'Give the camera a name first.';

  @override
  String get addFamilyHelp =>
      'They need the GaitSafe AI app and their own account first. Enter the email they signed up with; they will then see the walks and get the alerts too.';

  @override
  String get nameExampleCom => 'name@example.com';

  @override
  String get addToFamily => 'Add to family';

  @override
  String get enterAnEmailAddress => 'Enter an email address.';

  @override
  String get addedToYourFamily => 'Added to your family';

  @override
  String get noOneIsAddedInThis => 'No one is added in this sample.';

  @override
  String noAccountYet(Object email) {
    return '$email has no GaitSafe AI account yet. Ask them to install the app and sign up, then add them here.';
  }

  @override
  String get theyAreAlreadyInYourFamily => 'They are already in your family.';

  @override
  String get alerts => 'Alerts';

  @override
  String get alertsOnThisPhone => 'Alerts on this phone';

  @override
  String get checkOnHim => 'Check on him';

  @override
  String get bigSwayOnAWalk => 'Big sway on a walk';

  @override
  String get walkingChanged => 'Walking changed';

  @override
  String get dailyCheck => 'Daily check';

  @override
  String get cameraOff => 'Camera off';

  @override
  String get display => 'Display';

  @override
  String get language => 'Language';

  @override
  String get textSize => 'Text size';

  @override
  String get privacy => 'Privacy';

  @override
  String get walkRecordings => 'Walk recordings';

  @override
  String get howYourDataIsUsed => 'How your data is used';

  @override
  String get account => 'Account';

  @override
  String get changePassword => 'Change password';

  @override
  String get deleteAccount => 'Delete account';

  @override
  String get deleteAccount2 => 'Delete account?';

  @override
  String get yourAccountAndWalkHistoryWill =>
      'Your account and walk history will be deleted. This cannot be undone.';

  @override
  String get delete => 'Delete';

  @override
  String get about => 'About';

  @override
  String get appVersion => 'App version';

  @override
  String get currentPassword => 'Current password';

  @override
  String get yourPassword => 'Your password';

  @override
  String get newPassword => 'New password';

  @override
  String get atLeast8Characters => 'At least 8 characters';

  @override
  String get newPasswordAgain => 'New password again';

  @override
  String get typeItAgain => 'Type it again';

  @override
  String get enterYourCurrentPassword => 'Enter your current password.';

  @override
  String get useAtLeast8Characters => 'Use at least 8 characters.';

  @override
  String get theTwoNewPasswordsDoNot => 'The two new passwords do not match.';

  @override
  String get nothingIsSavedInThisSample => 'Nothing is saved in this sample.';

  @override
  String get passwordChanged => 'Password changed';

  @override
  String get eachWalkIsRecordedByThe =>
      'Each walk is recorded by the camera and analysed online by GaitSafe AI.';

  @override
  String walkRecordingsText(Object text) {
    return 'Walk recordings: $text.';
  }

  @override
  String get onlyFamilyOnThisAccountCan =>
      'Only family on this account can see the results.';

  @override
  String get theAppLooksForChangesIn =>
      'The app looks for changes in how he walks and tells you when it is worth checking on him.';

  @override
  String get itIsNotADiagnosisIt =>
      'It is not a diagnosis. It cannot detect, predict or rule out a stroke. Its fall alert is new and can miss falls: in tests it found about 9 of 10 staged falls and wrongly alerted on about 4 in 10 other movements.';

  @override
  String get numbersThatStartWithAboutAre =>
      'Numbers that start with \"about\" are estimates. Values from the front camera are a guide, not an exact measurement.';

  @override
  String get standard => 'Standard';

  @override
  String get large => 'Large';

  @override
  String get largest => 'Largest';

  @override
  String get male => 'Male';

  @override
  String get female => 'Female';

  @override
  String get enterYourName => 'Enter your name.';

  @override
  String get enterAValidEmailAddress => 'Enter a valid email address.';

  @override
  String get useAtLeast8CharactersFor =>
      'Use at least 8 characters for the password.';

  @override
  String get enterAPhoneNumberWith7 =>
      'Enter a phone number with 7 to 15 digits, or leave it empty.';

  @override
  String get gaitsafeAiLogo => 'GaitSafe AI logo';

  @override
  String get knowHowYourLovedOneIs =>
      'Know how your loved one is walking, every day.';

  @override
  String get password => 'Password';

  @override
  String get logIn => 'Log in';

  @override
  String get forgotPassword => 'Forgot password?';

  @override
  String get resetPassword => 'Reset password';

  @override
  String get resetPasswordIntro =>
      'Enter the email you signed up with. We will email you a 6-digit code.';

  @override
  String get emailMeACode => 'Email me a code';

  @override
  String resetCodeSent(Object email) {
    return 'If $email has an account, a code is on its way. It works for 15 minutes. Not there? Check your spam folder.';
  }

  @override
  String get resetCode => 'Code';

  @override
  String get sixDigitCode => '6-digit code';

  @override
  String get setNewPassword => 'Set new password';

  @override
  String get sendANewCode => 'Send a new code';

  @override
  String get enterTheCodeFromEmail => 'Enter the 6-digit code from the email.';

  @override
  String get resetCodeWrong =>
      'The code is wrong or has expired. Check it, or send a new code.';

  @override
  String get resetEmailUnavailable =>
      'The code cannot be emailed right now. Please try again later.';

  @override
  String get resetNeedsServer =>
      'This sample app has no server, so no code can be emailed.';

  @override
  String get passwordChangedSignIn =>
      'Password changed. Sign in with your new password.';

  @override
  String get ok => 'OK';

  @override
  String get newHere => 'New here? ';

  @override
  String get createAnAccount => 'Create an account';

  @override
  String stepOf2(Object step) {
    return 'Step $step of 2';
  }

  @override
  String get aboutYou => 'About you';

  @override
  String get youWillGetTheAlerts => 'You will get the alerts.';

  @override
  String get next => 'Next';

  @override
  String get alreadyHaveAnAccount => 'Already have an account? ';

  @override
  String get thePersonTheCameraWillWatch => 'The person the camera will watch.';

  @override
  String get ageOptional => 'Age (optional)';

  @override
  String get genderOptional => 'Gender (optional)';

  @override
  String get heightCmOptional => 'Height (cm, optional)';

  @override
  String get createAccount => 'Create account';

  @override
  String get skipForNow => 'Skip for now';

  @override
  String get youCanAddThePersonLater =>
      'You can add the person later in Profile.';

  @override
  String get sonOrDaughter => 'Son or daughter';

  @override
  String get spouse => 'Spouse';

  @override
  String get caregiver => 'Caregiver';

  @override
  String get other => 'Other';

  @override
  String get rightNow => 'Right now';

  @override
  String get notADiagnosisFaceArmOr =>
      'Not a diagnosis. Face, arm or speech problems: call 999.';

  @override
  String get noAlertToday => 'No alert today';

  @override
  String get takeALook => 'Take a look';

  @override
  String get alert => 'Alert';

  @override
  String get walkingSlowerThanUsualToday => 'Walking slower than usual today';

  @override
  String get notADiagnosis => 'Not a diagnosis. ';

  @override
  String get setUpGaitsafe => 'Set up GaitSafe';

  @override
  String get walksAreWatchedOnceBothSteps =>
      'Walks are watched once both steps are done.';

  @override
  String get afterThePersonIsAdded => 'After the person is added';

  @override
  String get pastDays => 'Past days';

  @override
  String get pickAnotherDate => 'Pick another date';

  @override
  String dateShowPastDays(Object date) {
    return '$date, show past days';
  }

  @override
  String get bigSwayOnThe1042 => 'Big sway on the 10:42 walk';

  @override
  String get viewRecording => 'View recording';

  @override
  String get openAlert => 'Open alert';

  @override
  String get heSFine => 'He\'s fine';

  @override
  String get walkingDifferentFromUsualToday =>
      'Walking different from usual today';

  @override
  String get walkingDiffersFromHealthyAdultsToday =>
      'Walking differs from healthy adults today (not compared with his own yet)';

  @override
  String colonMetrics(Object metrics) {
    return ': $metrics';
  }

  @override
  String daysToCheck(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '$n days to check on him',
      one: '1 day to check on him',
    );
    return '$_temp0';
  }

  @override
  String daysToLook(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '$n days to look at',
      one: '1 day to look at',
    );
    return '$_temp0';
  }

  @override
  String get bigSwayThisWeek => 'Big sway this week';

  @override
  String get possibleFallThisWeek => 'Possible fall this week';

  @override
  String get fallAndSwayThisWeek => 'Possible fall and big sway this week';

  @override
  String get walkingChangeThisWeek => 'Walking change this week';

  @override
  String get noAlert => 'No alert';

  @override
  String get noAlertThisWeek => 'No alert this week';

  @override
  String get t1DayToLookAt => '1 day to look at';

  @override
  String get paceLowerThanUsualToday => 'Pace lower than usual today';

  @override
  String get t1WalkToCheck => '1 walk to check';

  @override
  String get bigSwayToday => 'Big sway today';

  @override
  String get noWalkingChangeThisWeek => 'No walking change this week';

  @override
  String get thisWeek => 'This week';

  @override
  String get days => 'days';

  @override
  String get nothingFlagged => 'nothing flagged';

  @override
  String get takeALook2 => 'take a look';

  @override
  String get checkOnHim2 => 'check on him';

  @override
  String get tooFewWalks => 'too few walks';

  @override
  String get todaySWalks => 'Today\'s walks';

  @override
  String get walks => 'Walks';

  @override
  String nWalks(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '$n walks',
      one: '1 walk',
    );
    return '$_temp0';
  }

  @override
  String get seeAll => 'See all';

  @override
  String walksAround(Object n, Object time) {
    return '$n walks around $time';
  }

  @override
  String get pleaseTakeALook => 'Please take a look';

  @override
  String get tooFewWalks2 => 'Too few walks';

  @override
  String get todaySAssessment => 'Today\'s assessment';

  @override
  String get dayAssessment => 'Day assessment';

  @override
  String walkingPatternCheck(Object result) {
    return 'Walking pattern check: $result';
  }

  @override
  String get sway => 'Sway';

  @override
  String get needsTheHeightAndTheCamera =>
      'Needs the height and the camera view angle (Profile, Camera), then new walks.';

  @override
  String get noValueForThisDay => 'No value for this day.';

  @override
  String get swayCheck => 'Sway check';

  @override
  String get theSwayCheckComparesEachWalk =>
      'The sway check compares each walk with his usual sway.';

  @override
  String get itStartsOnceTheAppHas =>
      'It starts once the app has seen enough of his walks. Until then it cannot say anything.';

  @override
  String get notEnoughData => 'Not enough data';

  @override
  String get t12Am => '12 am';

  @override
  String get t6Am => '6 am';

  @override
  String get noon => 'Noon';

  @override
  String get t6Pm => '6 pm';

  @override
  String get midnight => 'Midnight';

  @override
  String get listSep => ', ';

  @override
  String get cadence => 'Cadence';

  @override
  String get strideTime => 'Stride time';

  @override
  String get stanceLeft => 'Stance left';

  @override
  String get stanceRight => 'Stance right';

  @override
  String get leftRight => 'Left / right';

  @override
  String get variability => 'Variability';

  @override
  String get speed => 'Speed';

  @override
  String get strideLength => 'Stride length';

  @override
  String get stepWidth => 'Step width';

  @override
  String get min => '/min';

  @override
  String get stepsMin => 'steps/min';

  @override
  String get mS => 's';

  @override
  String get mSeconds => 'seconds';

  @override
  String get torsoLengths => 'torso lengths';

  @override
  String get mM => 'm';

  @override
  String get mSEstimate => 'm/s, estimate';

  @override
  String get mEstimate => 'm, estimate';

  @override
  String get mEstimateNotAccurate => 'm, estimate, not accurate';

  @override
  String get mLower => 'lower';

  @override
  String get mHigher => 'higher';

  @override
  String get mSlower => 'slower';

  @override
  String get mFaster => 'faster';

  @override
  String get mLess => 'less';

  @override
  String get mMore => 'more';

  @override
  String get mQuicker => 'quicker';

  @override
  String get mSteadier => 'steadier';

  @override
  String get mMoreUneven => 'more uneven';

  @override
  String get insideHisUsualRange => 'Inside his usual range';

  @override
  String get hisUsualRangeIsNotKnown => 'His usual range is not known yet';

  @override
  String get steadyThisWeek => 'Steady this week';

  @override
  String get shareOfEachStepWithThe =>
      'Share of each step with the foot on the ground';

  @override
  String get t100MeansBothSidesTake =>
      '1.00 means both sides take the same time';

  @override
  String get doNotRelyOnThisNumber => 'Do not rely on this number';

  @override
  String get howManyStepsHeTakesIn => 'How many steps he takes in a minute.';

  @override
  String get howFarHisUpperBodyMoves =>
      'How far his upper body moves from side to side on a walk, in torso lengths. Sway alerts use a separate check that compares each walk with his own earlier walks.';

  @override
  String get theTimeForTwoStepsOne =>
      'The time for two steps, one with each foot.';

  @override
  String get howLongEachFootStaysOn =>
      'How long each foot stays on the ground during a step.';

  @override
  String get howMuchOfEachStepHis =>
      'How much of each step his right foot stays on the floor.';

  @override
  String get fromTheCameraTheTimeThe =>
      'From the camera, the time the right foot is still on the floor in each step. Front-view values are rough (about 6-10 points off in the lab check).';

  @override
  String get comparesTheTimeOfHisLeft =>
      'Compares the time of his left and right steps: 1.00 means both sides take the same time.';

  @override
  String get howMuchTheTimeOfEach =>
      'How much the time of each stride changes during a walk.';

  @override
  String get howFastHeWalks => 'How fast he walks.';

  @override
  String get theDistanceCoveredInTwoSteps =>
      'The distance covered in two steps.';

  @override
  String get howFarApartHisFeetAre =>
      'How far apart his feet are from side to side.';

  @override
  String get notShownThisValueIsToo =>
      'Not shown: this value is too rough to compare.';

  @override
  String get aRoughEstimateFromHisHeight =>
      'A rough estimate from his height. One camera often gets this wrong.';

  @override
  String get fromTheFrontCameraFrontValues =>
      'From the front camera. Front values are a guide: they are not yet checked against a lab measurement.';

  @override
  String get fromTheFrontCameraFrontValues2 =>
      'From the front camera. Front values are a guide: they are not yet checked against a lab measurement. Treat this as a rough value.';

  @override
  String get anEstimateFromHisHeightAnd =>
      'An estimate from his height and the camera. It is not an exact measurement.';

  @override
  String get notKnownYet => 'Not known yet';

  @override
  String get notKnownYetHisUsualRange =>
      'Not known yet: his usual range appears after more days of walks.';

  @override
  String get t101To109StepsAMinute => '101 to 109 steps a minute.';

  @override
  String get t012To015 => '0.12 to 0.15.';

  @override
  String get t109To119Seconds => '1.09 to 1.19 seconds.';

  @override
  String get t60To63Percent => '60 to 63 percent.';

  @override
  String get t100To104 => '1.00 to 1.04.';

  @override
  String get t22To34Percent => '2.2 to 3.4 percent.';

  @override
  String get about09To10 => 'About 0.9 to 1.0 metres a second.';

  @override
  String get about10To12 => 'About 1.0 to 1.2 metres.';

  @override
  String get towardsCamera => 'Towards camera';

  @override
  String get awayFromCamera => 'Away from camera';

  @override
  String get frontView => 'Front view';

  @override
  String get sideView => 'Side view';

  @override
  String get thisWk => 'This wk';

  @override
  String get watchingForWalks => 'Watching for walks';

  @override
  String get idle => 'Idle';

  @override
  String get recordingAWalk => 'Recording a walk';

  @override
  String get uploadingAWalk => 'Uploading a walk';

  @override
  String get showingTheLivePicture => 'Showing the live picture';

  @override
  String get notResponding => 'Not responding';

  @override
  String get notConnectedYet => 'Not connected yet';

  @override
  String couldNotUpdate(Object when) {
    return 'Could not update. Showing data from $when.';
  }

  @override
  String updatingShowing(Object when) {
    return 'Updating… showing data from $when.';
  }

  @override
  String get never2 => 'never';

  @override
  String get justNow => 'just now';

  @override
  String minAgo(Object n) {
    return '$n min ago';
  }

  @override
  String hoursAgo(Object n) {
    return '$n h ago';
  }

  @override
  String get cameraOn => 'Camera on';

  @override
  String cameraOnLastSeen(Object when) {
    return 'Camera on, last seen $when';
  }

  @override
  String get walksAreNotSeenUntilA =>
      'Walks are not seen until a camera is in contact.';

  @override
  String sinceNotSeen(Object when) {
    return 'Since $when. Walks after that are not seen.';
  }

  @override
  String get whenTheCameraStopsSending => 'When the camera stops sending';

  @override
  String get keptForAShortTimeThen => 'Kept for a short time, then deleted';

  @override
  String get deletedAfterEachWalkIsAnalysed =>
      'Deleted after each walk is analysed';

  @override
  String get today => 'Today';

  @override
  String get yesterday => 'Yesterday';

  @override
  String get earlier => 'Earlier';

  @override
  String noContactSeconds(Object n) {
    return 'No contact for $n seconds';
  }

  @override
  String noContactMinutes(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'No contact for $n minutes',
      one: 'No contact for 1 minute',
    );
    return '$_temp0';
  }

  @override
  String keptHours(Object n) {
    return 'Kept for $n hours, then deleted';
  }

  @override
  String keptDays(Object n) {
    return 'Kept for $n days, then deleted';
  }

  @override
  String get analysed => 'Analysed';

  @override
  String get tooShort => 'Too short';

  @override
  String get bigSway => 'Big sway';

  @override
  String get possibleFall => 'Possible fall';

  @override
  String get noWalksOnThisDay => 'No walks on this day.';

  @override
  String dateStrides(Object date, Object n) {
    return '$date, $n strides';
  }

  @override
  String get watchThisWalk => 'Watch this walk.';

  @override
  String get tooShortToMeasure => 'Too short to measure.';

  @override
  String metricWhatMeans(Object metric) {
    return '$metric: what this means';
  }

  @override
  String get lowerThanUsual => 'Lower than usual';

  @override
  String get higherThanUsual => 'Higher than usual';

  @override
  String get estimate => 'Estimate';

  @override
  String get notAccurate => 'Not accurate';

  @override
  String get t100Even => '1.00 = even';

  @override
  String get closeToEven => 'Close to even';

  @override
  String get roughValue => 'Rough value';

  @override
  String get usualRange => 'Usual range';

  @override
  String get belowHisUsualRange => 'Below his usual range';

  @override
  String get aboveHisUsualRange => 'Above his usual range';

  @override
  String get last7Days => 'Last 7 days';

  @override
  String get last30Days => 'Last 30 days';

  @override
  String get t7Days => '7 days';

  @override
  String get t30Days => '30 days';

  @override
  String get whatItMeans => 'What it means';

  @override
  String get howItIsMeasured => 'How it is measured';

  @override
  String footDown(Object n) {
    return 'Foot down $n%';
  }

  @override
  String footInAir(Object n) {
    return 'Foot in the air $n%';
  }

  @override
  String get hisLeftAndRightStepsTake =>
      'His left and right steps take about the same time.';

  @override
  String oneSideLonger(Object n) {
    return 'One side\'s steps take $n % longer than the other\'s.';
  }

  @override
  String get analysis => 'Analysis';

  @override
  String get noWalksYet => 'No walks yet';

  @override
  String get trendsAppearHereOnceTheCamera =>
      'Trends appear here once the camera has seen walks.';

  @override
  String get trend => 'Trend';

  @override
  String unitAverage(Object unit) {
    return '$unit, average';
  }

  @override
  String get couldNotLoadTheYearTap =>
      'Could not load the year. Tap Year to try again.';

  @override
  String get loadingTheYear => 'Loading the year…';

  @override
  String get couldNotLoadTheTrendsPull =>
      'Could not load the trends. Pull down to try again.';

  @override
  String get loadingTheTrends => 'Loading the trends…';

  @override
  String last30Summary(Object clear, Object look, Object check, Object few) {
    return '$clear days nothing flagged, $look to look at, $check to check on him, $few too few walks';
  }

  @override
  String get tooFew => 'too few';

  @override
  String get recentDays => 'Recent days';

  @override
  String get days2 => 'Days';

  @override
  String get week => 'Week';

  @override
  String get month => 'Month';

  @override
  String get year => 'Year';

  @override
  String get couldNotLoadTryAgain => 'Could not load. Try again.';

  @override
  String get back => 'Back';

  @override
  String pleaseWait(Object text) {
    return '$text, please wait';
  }

  @override
  String get showPassword => 'Show password';

  @override
  String get cancel => 'Cancel';

  @override
  String get aboutWord => 'about ';

  @override
  String get home => 'Home';

  @override
  String weekOf(Object d) {
    return 'Week of $d';
  }

  @override
  String get noWalksInThisPeriodYet => 'No walks in this period yet.';

  @override
  String trendFromTo(
    Object first,
    Object last,
    Object n,
    Object low,
    Object high,
  ) {
    return 'Trend from $first to $last, $n values between $low and $high';
  }

  @override
  String get theRecordingOfThisWalkIs =>
      'The recording of this walk is not kept.';

  @override
  String get couldNotLoadTheRecordingCheck =>
      'Could not load the recording. Check the connection and try again.';

  @override
  String get walkRecording => 'Walk recording';

  @override
  String get loadingTheRecording => 'Loading the recording…';

  @override
  String playerPosition(Object at, Object total) {
    return '$at of $total, as filmed by the camera';
  }

  @override
  String get playAgain => 'Play again';

  @override
  String get onlyTheFamilyCanWatchIt =>
      'Only the family can watch it. Nothing is saved on this phone.';

  @override
  String get snapshotFromTheCorridorCameraPlaceholder =>
      'Snapshot from the corridor camera (placeholder picture). Play the recording';

  @override
  String get allowNearbyDevicesForGaitsafeAi =>
      'Allow \"Nearby devices\" for GaitSafe AI to find the camera.';

  @override
  String get turnOnBluetoothToFindThe =>
      'Turn on Bluetooth to find the camera.';

  @override
  String get turnOnLocationToFindThe =>
      'Turn on Location to find the camera (older Android).';

  @override
  String get thisPhoneCannotUseBluetoothHere =>
      'This phone cannot use Bluetooth here.';

  @override
  String settingsNotReached(Object error) {
    return 'The settings did not reach the camera over Bluetooth ($error).';
  }

  @override
  String get bluetoothSearchStoppedTryAgain =>
      'Bluetooth search stopped. Try again.';

  @override
  String couldNotConnectCamera(Object error) {
    return 'Could not connect to the camera ($error). Hold its button for 5 s again, then search.';
  }

  @override
  String bluetoothError(Object error) {
    return 'Bluetooth error: $error';
  }

  @override
  String wifiWrongPassword(Object ssid) {
    return 'The camera could not join \"$ssid\": the password was not accepted.';
  }

  @override
  String wifiFull(Object ssid) {
    return '\"$ssid\" is full: too many devices are connected. Raise its device limit or disconnect one, then try again.';
  }

  @override
  String wifiOther(Object ssid) {
    return 'The camera could not join \"$ssid\". It works only with 2.4 GHz home Wi-Fi with a password; try again closer to the router.';
  }

  @override
  String wifiNotFound(Object ssid) {
    return 'The camera cannot see \"$ssid\" any more. Move it closer to the router.';
  }

  @override
  String get gaitsafeAiDidNotAcceptThe =>
      'GaitSafe AI did not accept the camera. Add the camera again.';

  @override
  String cannotReachServer(Object ssid) {
    return 'The camera joined \"$ssid\" but cannot reach GaitSafe AI. Check that this Wi-Fi has internet, then try again.';
  }

  @override
  String cannotReachComputer(Object ssid, Object api) {
    return 'The camera joined \"$ssid\" but cannot reach $api. That computer must be on the same Wi-Fi.';
  }

  @override
  String get theCameraDidNotUnderstandThe =>
      'The camera did not understand the settings. Try again.';

  @override
  String get noAnswerFromTheCameraIf =>
      'No answer from the camera. If its light turned green it is bound; otherwise try again.';

  @override
  String bindName(Object name) {
    return 'Bind $name';
  }

  @override
  String get connectingToTheCamera => 'Connecting to the camera…';

  @override
  String get theCameraIsConnectingToThe =>
      'The camera is connecting to the Wi-Fi (up to 30 s)…';

  @override
  String get boundTheCameraRestartsAndShows =>
      'Bound. The camera restarts and shows as online in about 30 s.';

  @override
  String get done => 'Done';

  @override
  String get holdTheButtonOnTheCamera =>
      'Hold the button on the camera for 5 seconds, until its light blinks blue. Keep this phone near it.';

  @override
  String get searching => 'Searching…';

  @override
  String get tapToBind => 'Tap to bind';

  @override
  String get searchForTheCamera => 'Search for the camera';

  @override
  String get chooseTheHomeWiFiFor =>
      'Choose the home Wi-Fi for the camera. The password goes only to the camera; it is not saved.';

  @override
  String get theCameraSeesNoWiFi => 'The camera sees no Wi-Fi';

  @override
  String get needsASignInNotSupported => 'Needs a sign-in: not supported';

  @override
  String get strong => 'Strong';

  @override
  String get fair => 'Fair';

  @override
  String get weak => 'Weak';

  @override
  String get wiFiPassword => 'Wi-Fi password';

  @override
  String passwordOf(Object ssid) {
    return 'Password of $ssid';
  }

  @override
  String get bindCamera => 'Bind camera';

  @override
  String get cannotConnectServer => 'Cannot connect to GaitSafe AI.';

  @override
  String get checkPluggedIn =>
      'Check that it is plugged in and its Wi-Fi is on.';

  @override
  String offlineOpenAgain(Object check) {
    return '$check When the camera shows Online again, open the picture again.';
  }

  @override
  String get theCameraIsOffline => 'The camera is offline';

  @override
  String get checkThePhoneSInternetConnection =>
      'Check the phone\'s internet connection.';

  @override
  String get theCameraHasNotSentA => 'The camera has not sent a picture';

  @override
  String get turningOnThePicture => 'Turning on the picture…';

  @override
  String get cameraPicture => 'Camera picture';

  @override
  String get livePictureHelp =>
      'Live picture for aiming the camera; walks are not recorded while it is open. Nothing is saved, and it stops when you leave.';

  @override
  String get connecting => 'Connecting';

  @override
  String get gettingTodaySWalks => 'Getting today\'s walks';

  @override
  String get almostReady => 'Almost ready';

  @override
  String get ready => 'Ready';

  @override
  String get loading => 'Loading';

  @override
  String get notReceived => 'Not received';

  @override
  String get theCameraDidNotSendThis =>
      'The camera did not send this walk in full, so it could not be analysed.';

  @override
  String get differsFromTheWalkingOfHealthy =>
      'Differs from the walking of healthy adults (not compared with his own walking yet).';

  @override
  String get differentFromHisUsualWalking => 'Different from his usual walking';

  @override
  String get fallVideoReady => 'Fall video ready';

  @override
  String get cameraBackOn => 'Camera back on';

  @override
  String get dailyWalkingCheck => 'Daily walking check';

  @override
  String swayedMoreSummary(Object score, Object limit) {
    return 'Swayed more than usual on a walk (score $score, usual up to $limit)';
  }

  @override
  String get thisIsAnEstimateSoIt =>
      'This is an estimate, so it is not compared with his usual.';

  @override
  String aboutRange(Object lo, Object hi, Object unit) {
    return 'About $lo to $hi $unit.';
  }

  @override
  String notKnownYetDays(Object needed, Object sofar) {
    return 'Not known yet: his usual range appears after $needed days of walks ($sofar so far).';
  }

  @override
  String upTo(Object limit) {
    return 'up to $limit';
  }

  @override
  String get analysing => 'Analysing';

  @override
  String get thisWalkIsStillBeingReceived =>
      'This walk is still being received or analysed.';

  @override
  String get notAnalysed => 'Not analysed';

  @override
  String get thisWalkCouldNotBeAnalysed => 'This walk could not be analysed.';

  @override
  String get notMeasured => 'Not measured';

  @override
  String get thisWalkDidNotPassThe =>
      'This walk did not pass the quality check.';

  @override
  String get tooLong => 'Too long';

  @override
  String get lowFrameRate => 'Choppy video';

  @override
  String get noOneSeen => 'No one seen';

  @override
  String get bodyOutOfView => 'Body out of view';

  @override
  String get bodyUnclear => 'Body unclear';

  @override
  String get legsUnclear => 'Legs unclear';

  @override
  String get noClearView => 'No clear view';

  @override
  String get tooDark => 'Too dark';

  @override
  String get tooBright => 'Too bright';

  @override
  String get stepTime => 'Step time';

  @override
  String dayFlagged(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'Flagged, $n walks',
      one: 'Flagged, 1 walk',
    );
    return '$_temp0';
  }

  @override
  String dayFlaggedSoFar(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'Flagged, $n walks so far',
      one: 'Flagged, 1 walk so far',
    );
    return '$_temp0';
  }

  @override
  String dayNoFlag(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'No flag raised, $n walks',
      one: 'No flag raised, 1 walk',
    );
    return '$_temp0';
  }

  @override
  String dayNoFlagSoFar(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'No flag raised, $n walks so far',
      one: 'No flag raised, 1 walk so far',
    );
    return '$_temp0';
  }

  @override
  String dayNotAssessed(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'Not assessed: too few usable steps that day ($n walks)',
      one: 'Not assessed: too few usable steps that day (1 walk)',
    );
    return '$_temp0';
  }

  @override
  String dayNotAssessedYet(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other:
          'Not assessed yet: too few usable steps ($n walks so far). A few more walks towards the camera are needed',
      one:
          'Not assessed yet: too few usable steps (1 walk so far). A few more walks towards the camera are needed',
    );
    return '$_temp0';
  }

  @override
  String get swayNoteEarlier =>
      'He swayed more on this walk than on any of his earlier walks. The sway check is new and can be wrong. This is not a diagnosis.';

  @override
  String swayNoteEarlierAt(Object sec) {
    return 'He swayed more on this walk ($sec s in) than on any of his earlier walks. The sway check is new and can be wrong. This is not a diagnosis.';
  }

  @override
  String swayNoteLast(Object n) {
    return 'He swayed more on this walk than on any of his last $n walks. The sway check is new and can be wrong. This is not a diagnosis.';
  }

  @override
  String swayNoteLastAt(Object sec, Object n) {
    return 'He swayed more on this walk ($sec s in) than on any of his last $n walks. The sway check is new and can be wrong. This is not a diagnosis.';
  }

  @override
  String get fullStop => '.';

  @override
  String get sampleData => 'Sample data';

  @override
  String get fallWhatToDo =>
      'Call or visit him now. Ask whether he can get up and whether he is hurt.';

  @override
  String get fallCall999 =>
      'If he cannot get up, is hurt or does not answer: call 999 now.';

  @override
  String get noResult => 'No result';

  @override
  String get usualRangeNotKnownYet => 'Usual range not known yet';

  @override
  String fewStridesNote(int n) {
    return 'Only $n strides on this walk: too few to judge it on its own. Read these numbers as rough; the day\'s result puts all of the day\'s walks together.';
  }

  @override
  String fewDaysNote(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: 'Only $n days in this period have a value.',
      one: 'Only 1 day in this period has a value.',
    );
    return '$_temp0';
  }
}
