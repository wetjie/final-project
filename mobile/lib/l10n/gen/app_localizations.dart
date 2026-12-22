import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_zh.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('zh'),
  ];

  /// No description provided for @notifications.
  ///
  /// In en, this message translates to:
  /// **'Notifications'**
  String get notifications;

  /// No description provided for @markAllRead.
  ///
  /// In en, this message translates to:
  /// **'Mark all read'**
  String get markAllRead;

  /// No description provided for @noNotificationsYet.
  ///
  /// In en, this message translates to:
  /// **'No notifications yet'**
  String get noNotificationsYet;

  /// No description provided for @more.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get more;

  /// No description provided for @checked.
  ///
  /// In en, this message translates to:
  /// **'Checked'**
  String get checked;

  /// No description provided for @unread.
  ///
  /// In en, this message translates to:
  /// **'Unread'**
  String get unread;

  /// No description provided for @groupAndTime.
  ///
  /// In en, this message translates to:
  /// **'{group}, {time}'**
  String groupAndTime(Object group, Object time);

  /// No description provided for @whatToDo.
  ///
  /// In en, this message translates to:
  /// **'What to do'**
  String get whatToDo;

  /// No description provided for @callOrVisitHimAndAsk.
  ///
  /// In en, this message translates to:
  /// **'Call or visit him and ask how he feels.'**
  String get callOrVisitHimAndAsk;

  /// No description provided for @askHimHowHeIsFeeling.
  ///
  /// In en, this message translates to:
  /// **'Ask him how he is feeling today.'**
  String get askHimHowHeIsFeeling;

  /// No description provided for @checkThatTheCameraIsPlugged.
  ///
  /// In en, this message translates to:
  /// **'Check that the camera is plugged in and the Wi-Fi is on.'**
  String get checkThatTheCameraIsPlugged;

  /// No description provided for @nothingToDoWalksAreWatched.
  ///
  /// In en, this message translates to:
  /// **'Nothing to do: walks are watched again.'**
  String get nothingToDoWalksAreWatched;

  /// No description provided for @nothingToDoThisIsThe.
  ///
  /// In en, this message translates to:
  /// **'Nothing to do. This is the day\'s result, for your information.'**
  String get nothingToDoThisIsThe;

  /// No description provided for @faceDroopingArmWeaknessOrSlurred.
  ///
  /// In en, this message translates to:
  /// **'Face drooping, arm weakness or slurred speech: call 999 now.'**
  String get faceDroopingArmWeaknessOrSlurred;

  /// No description provided for @thisIsNotADiagnosisThe.
  ///
  /// In en, this message translates to:
  /// **'This is not a diagnosis. The app cannot detect a stroke, and its fall alert can miss falls.'**
  String get thisIsNotADiagnosisThe;

  /// No description provided for @youCheckedOnHim.
  ///
  /// In en, this message translates to:
  /// **'You checked on him'**
  String get youCheckedOnHim;

  /// No description provided for @iCheckedHeSFine.
  ///
  /// In en, this message translates to:
  /// **'I checked, he\'s fine'**
  String get iCheckedHeSFine;

  /// No description provided for @seeTheWalks.
  ///
  /// In en, this message translates to:
  /// **'See the walks'**
  String get seeTheWalks;

  /// No description provided for @getTheCameraBack.
  ///
  /// In en, this message translates to:
  /// **'Get the camera back'**
  String get getTheCameraBack;

  /// No description provided for @close.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get close;

  /// No description provided for @theVideoWillAppearHereOnce.
  ///
  /// In en, this message translates to:
  /// **'The video will appear here once the camera has uploaded the walk, usually within 1-2 minutes.'**
  String get theVideoWillAppearHereOnce;

  /// No description provided for @noRecordingBelongsToThisAlert.
  ///
  /// In en, this message translates to:
  /// **'No recording belongs to this alert.'**
  String get noRecordingBelongsToThisAlert;

  /// No description provided for @watchTheWalkToSeeWhether.
  ///
  /// In en, this message translates to:
  /// **'Watch the walk to see whether he is all right.'**
  String get watchTheWalkToSeeWhether;

  /// No description provided for @watch.
  ///
  /// In en, this message translates to:
  /// **'Watch'**
  String get watch;

  /// No description provided for @walkAt.
  ///
  /// In en, this message translates to:
  /// **'Walk at {time}'**
  String walkAt(Object time);

  /// No description provided for @thisRecordingWasDeletedAfter7.
  ///
  /// In en, this message translates to:
  /// **'This recording was deleted after 7 days.'**
  String get thisRecordingWasDeletedAfter7;

  /// No description provided for @alertRecordingsAreOff.
  ///
  /// In en, this message translates to:
  /// **'Alert recordings are off.'**
  String get alertRecordingsAreOff;

  /// No description provided for @settings.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get settings;

  /// No description provided for @recordingOfWalk.
  ///
  /// In en, this message translates to:
  /// **'Recording of the {time} walk'**
  String recordingOfWalk(Object time);

  /// No description provided for @deletedAfter7Days.
  ///
  /// In en, this message translates to:
  /// **'Deleted after 7 days'**
  String get deletedAfter7Days;

  /// No description provided for @timeWalk.
  ///
  /// In en, this message translates to:
  /// **'{time} walk'**
  String timeWalk(Object time);

  /// No description provided for @pause.
  ///
  /// In en, this message translates to:
  /// **'Pause'**
  String get pause;

  /// No description provided for @play.
  ///
  /// In en, this message translates to:
  /// **'Play'**
  String get play;

  /// No description provided for @placeholderPictureTheRealRecordingPlays.
  ///
  /// In en, this message translates to:
  /// **'Placeholder picture. The real recording plays here.'**
  String get placeholderPictureTheRealRecordingPlays;

  /// No description provided for @sidewaysSway.
  ///
  /// In en, this message translates to:
  /// **'Sideways sway'**
  String get sidewaysSway;

  /// No description provided for @thisWalk.
  ///
  /// In en, this message translates to:
  /// **'This walk'**
  String get thisWalk;

  /// No description provided for @swayCheckThisWalk.
  ///
  /// In en, this message translates to:
  /// **'Sway check, this walk'**
  String get swayCheckThisWalk;

  /// No description provided for @hisUsual.
  ///
  /// In en, this message translates to:
  /// **'His usual'**
  String get hisUsual;

  /// No description provided for @hisHighestBefore.
  ///
  /// In en, this message translates to:
  /// **'His highest before'**
  String get hisHighestBefore;

  /// No description provided for @thisWalkIsFarAboveHis.
  ///
  /// In en, this message translates to:
  /// **'This walk is far above his usual range'**
  String get thisWalkIsFarAboveHis;

  /// No description provided for @t1CheckTheCameraHasPower.
  ///
  /// In en, this message translates to:
  /// **'1. Check the camera has power.'**
  String get t1CheckTheCameraHasPower;

  /// No description provided for @t2CheckTheWiFiAt.
  ///
  /// In en, this message translates to:
  /// **'2. Check the Wi-Fi at home is on.'**
  String get t2CheckTheWiFiAt;

  /// No description provided for @t3UnplugTheCameraAndPlug.
  ///
  /// In en, this message translates to:
  /// **'3. Unplug the camera and plug it back in.'**
  String get t3UnplugTheCameraAndPlug;

  /// No description provided for @thePictureIsNoLongerKept.
  ///
  /// In en, this message translates to:
  /// **'The picture is no longer kept.'**
  String get thePictureIsNoLongerKept;

  /// No description provided for @pictureWhenTheFallWasSeen.
  ///
  /// In en, this message translates to:
  /// **'Picture when the fall was seen'**
  String get pictureWhenTheFallWasSeen;

  /// No description provided for @lastContactWhen.
  ///
  /// In en, this message translates to:
  /// **'Last contact {when}'**
  String lastContactWhen(Object when);

  /// No description provided for @lastContactSample.
  ///
  /// In en, this message translates to:
  /// **'Last contact 2 min ago'**
  String get lastContactSample;

  /// No description provided for @lastContactSample2.
  ///
  /// In en, this message translates to:
  /// **'Last contact 10:50'**
  String get lastContactSample2;

  /// No description provided for @online.
  ///
  /// In en, this message translates to:
  /// **'Online'**
  String get online;

  /// No description provided for @offline.
  ///
  /// In en, this message translates to:
  /// **'Offline'**
  String get offline;

  /// No description provided for @profile.
  ///
  /// In en, this message translates to:
  /// **'Profile'**
  String get profile;

  /// No description provided for @edit.
  ///
  /// In en, this message translates to:
  /// **'Edit'**
  String get edit;

  /// No description provided for @whoYouLookAfter.
  ///
  /// In en, this message translates to:
  /// **'Who you look after'**
  String get whoYouLookAfter;

  /// No description provided for @addThePersonYouLookAfter.
  ///
  /// In en, this message translates to:
  /// **'Add the person you look after'**
  String get addThePersonYouLookAfter;

  /// No description provided for @ageYears.
  ///
  /// In en, this message translates to:
  /// **'{age} years'**
  String ageYears(Object age);

  /// No description provided for @heightCm.
  ///
  /// In en, this message translates to:
  /// **'{height} cm'**
  String heightCm(Object height);

  /// No description provided for @morePeople.
  ///
  /// In en, this message translates to:
  /// **'More people'**
  String get morePeople;

  /// No description provided for @switchPerson.
  ///
  /// In en, this message translates to:
  /// **'Switch person'**
  String get switchPerson;

  /// No description provided for @addAPerson.
  ///
  /// In en, this message translates to:
  /// **'Add a person'**
  String get addAPerson;

  /// No description provided for @camera.
  ///
  /// In en, this message translates to:
  /// **'Camera'**
  String get camera;

  /// No description provided for @addACamera.
  ///
  /// In en, this message translates to:
  /// **'Add a camera'**
  String get addACamera;

  /// No description provided for @familyWhoGetAlerts.
  ///
  /// In en, this message translates to:
  /// **'Family who get alerts'**
  String get familyWhoGetAlerts;

  /// No description provided for @you.
  ///
  /// In en, this message translates to:
  /// **'You'**
  String get you;

  /// No description provided for @invited.
  ///
  /// In en, this message translates to:
  /// **'Invited'**
  String get invited;

  /// No description provided for @addAFamilyMember.
  ///
  /// In en, this message translates to:
  /// **'Add a family member'**
  String get addAFamilyMember;

  /// No description provided for @alertsLanguagePrivacyAccount.
  ///
  /// In en, this message translates to:
  /// **'Alerts, language, privacy, account'**
  String get alertsLanguagePrivacyAccount;

  /// No description provided for @aboutTheseResults.
  ///
  /// In en, this message translates to:
  /// **'About these results'**
  String get aboutTheseResults;

  /// No description provided for @logOut.
  ///
  /// In en, this message translates to:
  /// **'Log out?'**
  String get logOut;

  /// No description provided for @youWillStopSeeingAlertsOn.
  ///
  /// In en, this message translates to:
  /// **'You will stop seeing alerts on this phone.'**
  String get youWillStopSeeingAlertsOn;

  /// No description provided for @logOut2.
  ///
  /// In en, this message translates to:
  /// **'Log out'**
  String get logOut2;

  /// No description provided for @editProfile.
  ///
  /// In en, this message translates to:
  /// **'Edit profile'**
  String get editProfile;

  /// No description provided for @yourName.
  ///
  /// In en, this message translates to:
  /// **'Your name'**
  String get yourName;

  /// No description provided for @fullName.
  ///
  /// In en, this message translates to:
  /// **'Full name'**
  String get fullName;

  /// No description provided for @email.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get email;

  /// No description provided for @phoneOptional.
  ///
  /// In en, this message translates to:
  /// **'Phone (optional)'**
  String get phoneOptional;

  /// No description provided for @youAreHisOrHer.
  ///
  /// In en, this message translates to:
  /// **'You are his or her'**
  String get youAreHisOrHer;

  /// No description provided for @chooseOne.
  ///
  /// In en, this message translates to:
  /// **'Choose one'**
  String get chooseOne;

  /// No description provided for @save.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get save;

  /// No description provided for @saved.
  ///
  /// In en, this message translates to:
  /// **'Saved'**
  String get saved;

  /// No description provided for @enterAName.
  ///
  /// In en, this message translates to:
  /// **'Enter a name.'**
  String get enterAName;

  /// No description provided for @addedName.
  ///
  /// In en, this message translates to:
  /// **'Added {name}'**
  String addedName(Object name);

  /// No description provided for @thisPerson.
  ///
  /// In en, this message translates to:
  /// **'this person'**
  String get thisPerson;

  /// No description provided for @removeNameQ.
  ///
  /// In en, this message translates to:
  /// **'Remove {name}?'**
  String removeNameQ(Object name);

  /// No description provided for @removePersonBody.
  ///
  /// In en, this message translates to:
  /// **'If other family members also look after {name}, only you are removed and they keep everything. If you are the only one, {name} and all walks, alerts and cameras are deleted. This cannot be undone.'**
  String removePersonBody(Object name);

  /// No description provided for @remove.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get remove;

  /// No description provided for @removedName.
  ///
  /// In en, this message translates to:
  /// **'Removed {name}'**
  String removedName(Object name);

  /// No description provided for @name.
  ///
  /// In en, this message translates to:
  /// **'Name'**
  String get name;

  /// No description provided for @eGPapa.
  ///
  /// In en, this message translates to:
  /// **'e.g. Papa'**
  String get eGPapa;

  /// No description provided for @age.
  ///
  /// In en, this message translates to:
  /// **'Age'**
  String get age;

  /// No description provided for @eG72.
  ///
  /// In en, this message translates to:
  /// **'e.g. 72'**
  String get eG72;

  /// No description provided for @gender.
  ///
  /// In en, this message translates to:
  /// **'Gender'**
  String get gender;

  /// No description provided for @choose.
  ///
  /// In en, this message translates to:
  /// **'Choose'**
  String get choose;

  /// No description provided for @heightCm2.
  ///
  /// In en, this message translates to:
  /// **'Height (cm)'**
  String get heightCm2;

  /// No description provided for @eG165.
  ///
  /// In en, this message translates to:
  /// **'e.g. 165'**
  String get eG165;

  /// No description provided for @heightLetsTheAppEstimateWalking.
  ///
  /// In en, this message translates to:
  /// **'Height lets the app estimate walking speed and stride length.'**
  String get heightLetsTheAppEstimateWalking;

  /// No description provided for @add.
  ///
  /// In en, this message translates to:
  /// **'Add'**
  String get add;

  /// No description provided for @removeFromMyFamily.
  ///
  /// In en, this message translates to:
  /// **'Remove from my family'**
  String get removeFromMyFamily;

  /// No description provided for @theCameraHasNotReportedYet.
  ///
  /// In en, this message translates to:
  /// **'The camera has not reported yet'**
  String get theCameraHasNotReportedYet;

  /// No description provided for @cameraWatchingForWalks.
  ///
  /// In en, this message translates to:
  /// **'Camera: watching for walks'**
  String get cameraWatchingForWalks;

  /// No description provided for @cameraNotWatching.
  ///
  /// In en, this message translates to:
  /// **'Camera: not watching'**
  String get cameraNotWatching;

  /// No description provided for @waitingForTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Waiting for the camera…'**
  String get waitingForTheCamera;

  /// No description provided for @theCameraWillFollowWhenIt.
  ///
  /// In en, this message translates to:
  /// **'The camera will follow when it is back online'**
  String get theCameraWillFollowWhenIt;

  /// No description provided for @bindAgain.
  ///
  /// In en, this message translates to:
  /// **'Bind again?'**
  String get bindAgain;

  /// No description provided for @theCameraGetsANewKey.
  ///
  /// In en, this message translates to:
  /// **'The camera gets a new key and stops sending walks until it is bound over Bluetooth.'**
  String get theCameraGetsANewKey;

  /// No description provided for @continueText.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get continueText;

  /// No description provided for @status.
  ///
  /// In en, this message translates to:
  /// **'Status'**
  String get status;

  /// No description provided for @lastContact.
  ///
  /// In en, this message translates to:
  /// **'Last contact'**
  String get lastContact;

  /// No description provided for @never.
  ///
  /// In en, this message translates to:
  /// **'Never'**
  String get never;

  /// No description provided for @t2MinAgo.
  ///
  /// In en, this message translates to:
  /// **'2 min ago'**
  String get t2MinAgo;

  /// No description provided for @place.
  ///
  /// In en, this message translates to:
  /// **'Place'**
  String get place;

  /// No description provided for @now.
  ///
  /// In en, this message translates to:
  /// **'Now'**
  String get now;

  /// No description provided for @estimatedFromWhenItLastCalled.
  ///
  /// In en, this message translates to:
  /// **'Estimated from when it last called'**
  String get estimatedFromWhenItLastCalled;

  /// No description provided for @watchForWalks.
  ///
  /// In en, this message translates to:
  /// **'Watch for walks'**
  String get watchForWalks;

  /// No description provided for @bindAgain2.
  ///
  /// In en, this message translates to:
  /// **'Bind again'**
  String get bindAgain2;

  /// No description provided for @moveItToANewWi.
  ///
  /// In en, this message translates to:
  /// **'Move it to a new Wi-Fi'**
  String get moveItToANewWi;

  /// No description provided for @livePicture.
  ///
  /// In en, this message translates to:
  /// **'Live picture'**
  String get livePicture;

  /// No description provided for @toAimTheCamera.
  ///
  /// In en, this message translates to:
  /// **'To aim the camera'**
  String get toAimTheCamera;

  /// No description provided for @cameraViewAngleDegrees.
  ///
  /// In en, this message translates to:
  /// **'Camera view angle (degrees)'**
  String get cameraViewAngleDegrees;

  /// No description provided for @topToBottomOfThePicture.
  ///
  /// In en, this message translates to:
  /// **'Top to bottom of the picture'**
  String get topToBottomOfThePicture;

  /// No description provided for @viewAngleHelp.
  ///
  /// In en, this message translates to:
  /// **'With the height, this lets new walks estimate speed and stride length. Measure it: stand D metres away, note the height H that fills the picture; the angle is 2 × atan(H ÷ 2D).'**
  String get viewAngleHelp;

  /// No description provided for @saveAngle.
  ///
  /// In en, this message translates to:
  /// **'Save angle'**
  String get saveAngle;

  /// No description provided for @enterTheAngleInDegrees.
  ///
  /// In en, this message translates to:
  /// **'Enter the angle in degrees.'**
  String get enterTheAngleInDegrees;

  /// No description provided for @savedNewWalksWillUseIt.
  ///
  /// In en, this message translates to:
  /// **'Saved. New walks will use it.'**
  String get savedNewWalksWillUseIt;

  /// No description provided for @cameraNotWorking.
  ///
  /// In en, this message translates to:
  /// **'Camera not working?'**
  String get cameraNotWorking;

  /// No description provided for @removeCamera.
  ///
  /// In en, this message translates to:
  /// **'Remove camera'**
  String get removeCamera;

  /// No description provided for @removeCamera2.
  ///
  /// In en, this message translates to:
  /// **'Remove camera?'**
  String get removeCamera2;

  /// No description provided for @newWalksWillNotBeSeen.
  ///
  /// In en, this message translates to:
  /// **'New walks will not be seen.'**
  String get newWalksWillNotBeSeen;

  /// No description provided for @plugTheCameraInNearWhere.
  ///
  /// In en, this message translates to:
  /// **'Plug the camera in near where he usually walks, then give it a name.'**
  String get plugTheCameraInNearWhere;

  /// No description provided for @cameraName.
  ///
  /// In en, this message translates to:
  /// **'Camera name'**
  String get cameraName;

  /// No description provided for @eGLivingRoomCamera.
  ///
  /// In en, this message translates to:
  /// **'e.g. Living room camera'**
  String get eGLivingRoomCamera;

  /// No description provided for @eGLivingRoom.
  ///
  /// In en, this message translates to:
  /// **'e.g. Living room'**
  String get eGLivingRoom;

  /// No description provided for @addCamera.
  ///
  /// In en, this message translates to:
  /// **'Add camera'**
  String get addCamera;

  /// No description provided for @giveTheCameraANameFirst.
  ///
  /// In en, this message translates to:
  /// **'Give the camera a name first.'**
  String get giveTheCameraANameFirst;

  /// No description provided for @addFamilyHelp.
  ///
  /// In en, this message translates to:
  /// **'They need the GaitSafe AI app and their own account first. Enter the email they signed up with; they will then see the walks and get the alerts too.'**
  String get addFamilyHelp;

  /// No description provided for @nameExampleCom.
  ///
  /// In en, this message translates to:
  /// **'name@example.com'**
  String get nameExampleCom;

  /// No description provided for @addToFamily.
  ///
  /// In en, this message translates to:
  /// **'Add to family'**
  String get addToFamily;

  /// No description provided for @enterAnEmailAddress.
  ///
  /// In en, this message translates to:
  /// **'Enter an email address.'**
  String get enterAnEmailAddress;

  /// No description provided for @addedToYourFamily.
  ///
  /// In en, this message translates to:
  /// **'Added to your family'**
  String get addedToYourFamily;

  /// No description provided for @noOneIsAddedInThis.
  ///
  /// In en, this message translates to:
  /// **'No one is added in this sample.'**
  String get noOneIsAddedInThis;

  /// No description provided for @noAccountYet.
  ///
  /// In en, this message translates to:
  /// **'{email} has no GaitSafe AI account yet. Ask them to install the app and sign up, then add them here.'**
  String noAccountYet(Object email);

  /// No description provided for @theyAreAlreadyInYourFamily.
  ///
  /// In en, this message translates to:
  /// **'They are already in your family.'**
  String get theyAreAlreadyInYourFamily;

  /// No description provided for @alerts.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get alerts;

  /// No description provided for @alertsOnThisPhone.
  ///
  /// In en, this message translates to:
  /// **'Alerts on this phone'**
  String get alertsOnThisPhone;

  /// No description provided for @checkOnHim.
  ///
  /// In en, this message translates to:
  /// **'Check on him'**
  String get checkOnHim;

  /// No description provided for @bigSwayOnAWalk.
  ///
  /// In en, this message translates to:
  /// **'Big sway on a walk'**
  String get bigSwayOnAWalk;

  /// No description provided for @walkingChanged.
  ///
  /// In en, this message translates to:
  /// **'Walking changed'**
  String get walkingChanged;

  /// No description provided for @dailyCheck.
  ///
  /// In en, this message translates to:
  /// **'Daily check'**
  String get dailyCheck;

  /// No description provided for @cameraOff.
  ///
  /// In en, this message translates to:
  /// **'Camera off'**
  String get cameraOff;

  /// No description provided for @display.
  ///
  /// In en, this message translates to:
  /// **'Display'**
  String get display;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @textSize.
  ///
  /// In en, this message translates to:
  /// **'Text size'**
  String get textSize;

  /// No description provided for @privacy.
  ///
  /// In en, this message translates to:
  /// **'Privacy'**
  String get privacy;

  /// No description provided for @walkRecordings.
  ///
  /// In en, this message translates to:
  /// **'Walk recordings'**
  String get walkRecordings;

  /// No description provided for @howYourDataIsUsed.
  ///
  /// In en, this message translates to:
  /// **'How your data is used'**
  String get howYourDataIsUsed;

  /// No description provided for @account.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get account;

  /// No description provided for @changePassword.
  ///
  /// In en, this message translates to:
  /// **'Change password'**
  String get changePassword;

  /// No description provided for @deleteAccount.
  ///
  /// In en, this message translates to:
  /// **'Delete account'**
  String get deleteAccount;

  /// No description provided for @deleteAccount2.
  ///
  /// In en, this message translates to:
  /// **'Delete account?'**
  String get deleteAccount2;

  /// No description provided for @yourAccountAndWalkHistoryWill.
  ///
  /// In en, this message translates to:
  /// **'Your account and walk history will be deleted. This cannot be undone.'**
  String get yourAccountAndWalkHistoryWill;

  /// No description provided for @delete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get delete;

  /// No description provided for @about.
  ///
  /// In en, this message translates to:
  /// **'About'**
  String get about;

  /// No description provided for @appVersion.
  ///
  /// In en, this message translates to:
  /// **'App version'**
  String get appVersion;

  /// No description provided for @currentPassword.
  ///
  /// In en, this message translates to:
  /// **'Current password'**
  String get currentPassword;

  /// No description provided for @yourPassword.
  ///
  /// In en, this message translates to:
  /// **'Your password'**
  String get yourPassword;

  /// No description provided for @newPassword.
  ///
  /// In en, this message translates to:
  /// **'New password'**
  String get newPassword;

  /// No description provided for @atLeast8Characters.
  ///
  /// In en, this message translates to:
  /// **'At least 8 characters'**
  String get atLeast8Characters;

  /// No description provided for @newPasswordAgain.
  ///
  /// In en, this message translates to:
  /// **'New password again'**
  String get newPasswordAgain;

  /// No description provided for @typeItAgain.
  ///
  /// In en, this message translates to:
  /// **'Type it again'**
  String get typeItAgain;

  /// No description provided for @enterYourCurrentPassword.
  ///
  /// In en, this message translates to:
  /// **'Enter your current password.'**
  String get enterYourCurrentPassword;

  /// No description provided for @useAtLeast8Characters.
  ///
  /// In en, this message translates to:
  /// **'Use at least 8 characters.'**
  String get useAtLeast8Characters;

  /// No description provided for @theTwoNewPasswordsDoNot.
  ///
  /// In en, this message translates to:
  /// **'The two new passwords do not match.'**
  String get theTwoNewPasswordsDoNot;

  /// No description provided for @nothingIsSavedInThisSample.
  ///
  /// In en, this message translates to:
  /// **'Nothing is saved in this sample.'**
  String get nothingIsSavedInThisSample;

  /// No description provided for @passwordChanged.
  ///
  /// In en, this message translates to:
  /// **'Password changed'**
  String get passwordChanged;

  /// No description provided for @eachWalkIsRecordedByThe.
  ///
  /// In en, this message translates to:
  /// **'Each walk is recorded by the camera and analysed online by GaitSafe AI.'**
  String get eachWalkIsRecordedByThe;

  /// No description provided for @walkRecordingsText.
  ///
  /// In en, this message translates to:
  /// **'Walk recordings: {text}.'**
  String walkRecordingsText(Object text);

  /// No description provided for @onlyFamilyOnThisAccountCan.
  ///
  /// In en, this message translates to:
  /// **'Only family on this account can see the results.'**
  String get onlyFamilyOnThisAccountCan;

  /// No description provided for @theAppLooksForChangesIn.
  ///
  /// In en, this message translates to:
  /// **'The app looks for changes in how he walks and tells you when it is worth checking on him.'**
  String get theAppLooksForChangesIn;

  /// No description provided for @itIsNotADiagnosisIt.
  ///
  /// In en, this message translates to:
  /// **'It is not a diagnosis. It cannot detect, predict or rule out a stroke. Its fall alert is new and can miss falls: in tests it found about 9 of 10 staged falls and wrongly alerted on about 4 in 10 other movements.'**
  String get itIsNotADiagnosisIt;

  /// No description provided for @numbersThatStartWithAboutAre.
  ///
  /// In en, this message translates to:
  /// **'Numbers that start with \"about\" are estimates. Values from the front camera are a guide, not an exact measurement.'**
  String get numbersThatStartWithAboutAre;

  /// No description provided for @standard.
  ///
  /// In en, this message translates to:
  /// **'Standard'**
  String get standard;

  /// No description provided for @large.
  ///
  /// In en, this message translates to:
  /// **'Large'**
  String get large;

  /// No description provided for @largest.
  ///
  /// In en, this message translates to:
  /// **'Largest'**
  String get largest;

  /// No description provided for @male.
  ///
  /// In en, this message translates to:
  /// **'Male'**
  String get male;

  /// No description provided for @female.
  ///
  /// In en, this message translates to:
  /// **'Female'**
  String get female;

  /// No description provided for @enterYourName.
  ///
  /// In en, this message translates to:
  /// **'Enter your name.'**
  String get enterYourName;

  /// No description provided for @enterAValidEmailAddress.
  ///
  /// In en, this message translates to:
  /// **'Enter a valid email address.'**
  String get enterAValidEmailAddress;

  /// No description provided for @useAtLeast8CharactersFor.
  ///
  /// In en, this message translates to:
  /// **'Use at least 8 characters for the password.'**
  String get useAtLeast8CharactersFor;

  /// No description provided for @enterAPhoneNumberWith7.
  ///
  /// In en, this message translates to:
  /// **'Enter a phone number with 7 to 15 digits, or leave it empty.'**
  String get enterAPhoneNumberWith7;

  /// No description provided for @gaitsafeAiLogo.
  ///
  /// In en, this message translates to:
  /// **'GaitSafe AI logo'**
  String get gaitsafeAiLogo;

  /// No description provided for @knowHowYourLovedOneIs.
  ///
  /// In en, this message translates to:
  /// **'Know how your loved one is walking, every day.'**
  String get knowHowYourLovedOneIs;

  /// No description provided for @password.
  ///
  /// In en, this message translates to:
  /// **'Password'**
  String get password;

  /// No description provided for @logIn.
  ///
  /// In en, this message translates to:
  /// **'Log in'**
  String get logIn;

  /// No description provided for @forgotPassword.
  ///
  /// In en, this message translates to:
  /// **'Forgot password?'**
  String get forgotPassword;

  /// No description provided for @resetPassword.
  ///
  /// In en, this message translates to:
  /// **'Reset password'**
  String get resetPassword;

  /// No description provided for @resetPasswordIntro.
  ///
  /// In en, this message translates to:
  /// **'Enter the email you signed up with. We will email you a 6-digit code.'**
  String get resetPasswordIntro;

  /// No description provided for @emailMeACode.
  ///
  /// In en, this message translates to:
  /// **'Email me a code'**
  String get emailMeACode;

  /// No description provided for @resetCodeSent.
  ///
  /// In en, this message translates to:
  /// **'If {email} has an account, a code is on its way. It works for 15 minutes. Not there? Check your spam folder.'**
  String resetCodeSent(Object email);

  /// No description provided for @resetCode.
  ///
  /// In en, this message translates to:
  /// **'Code'**
  String get resetCode;

  /// No description provided for @sixDigitCode.
  ///
  /// In en, this message translates to:
  /// **'6-digit code'**
  String get sixDigitCode;

  /// No description provided for @setNewPassword.
  ///
  /// In en, this message translates to:
  /// **'Set new password'**
  String get setNewPassword;

  /// No description provided for @sendANewCode.
  ///
  /// In en, this message translates to:
  /// **'Send a new code'**
  String get sendANewCode;

  /// No description provided for @enterTheCodeFromEmail.
  ///
  /// In en, this message translates to:
  /// **'Enter the 6-digit code from the email.'**
  String get enterTheCodeFromEmail;

  /// No description provided for @resetCodeWrong.
  ///
  /// In en, this message translates to:
  /// **'The code is wrong or has expired. Check it, or send a new code.'**
  String get resetCodeWrong;

  /// No description provided for @resetEmailUnavailable.
  ///
  /// In en, this message translates to:
  /// **'The code cannot be emailed right now. Please try again later.'**
  String get resetEmailUnavailable;

  /// No description provided for @resetNeedsServer.
  ///
  /// In en, this message translates to:
  /// **'This sample app has no server, so no code can be emailed.'**
  String get resetNeedsServer;

  /// No description provided for @passwordChangedSignIn.
  ///
  /// In en, this message translates to:
  /// **'Password changed. Sign in with your new password.'**
  String get passwordChangedSignIn;

  /// No description provided for @ok.
  ///
  /// In en, this message translates to:
  /// **'OK'**
  String get ok;

  /// No description provided for @newHere.
  ///
  /// In en, this message translates to:
  /// **'New here? '**
  String get newHere;

  /// No description provided for @createAnAccount.
  ///
  /// In en, this message translates to:
  /// **'Create an account'**
  String get createAnAccount;

  /// No description provided for @stepOf2.
  ///
  /// In en, this message translates to:
  /// **'Step {step} of 2'**
  String stepOf2(Object step);

  /// No description provided for @aboutYou.
  ///
  /// In en, this message translates to:
  /// **'About you'**
  String get aboutYou;

  /// No description provided for @youWillGetTheAlerts.
  ///
  /// In en, this message translates to:
  /// **'You will get the alerts.'**
  String get youWillGetTheAlerts;

  /// No description provided for @next.
  ///
  /// In en, this message translates to:
  /// **'Next'**
  String get next;

  /// No description provided for @alreadyHaveAnAccount.
  ///
  /// In en, this message translates to:
  /// **'Already have an account? '**
  String get alreadyHaveAnAccount;

  /// No description provided for @thePersonTheCameraWillWatch.
  ///
  /// In en, this message translates to:
  /// **'The person the camera will watch.'**
  String get thePersonTheCameraWillWatch;

  /// No description provided for @ageOptional.
  ///
  /// In en, this message translates to:
  /// **'Age (optional)'**
  String get ageOptional;

  /// No description provided for @genderOptional.
  ///
  /// In en, this message translates to:
  /// **'Gender (optional)'**
  String get genderOptional;

  /// No description provided for @heightCmOptional.
  ///
  /// In en, this message translates to:
  /// **'Height (cm, optional)'**
  String get heightCmOptional;

  /// No description provided for @createAccount.
  ///
  /// In en, this message translates to:
  /// **'Create account'**
  String get createAccount;

  /// No description provided for @skipForNow.
  ///
  /// In en, this message translates to:
  /// **'Skip for now'**
  String get skipForNow;

  /// No description provided for @youCanAddThePersonLater.
  ///
  /// In en, this message translates to:
  /// **'You can add the person later in Profile.'**
  String get youCanAddThePersonLater;

  /// No description provided for @sonOrDaughter.
  ///
  /// In en, this message translates to:
  /// **'Son or daughter'**
  String get sonOrDaughter;

  /// No description provided for @spouse.
  ///
  /// In en, this message translates to:
  /// **'Spouse'**
  String get spouse;

  /// No description provided for @caregiver.
  ///
  /// In en, this message translates to:
  /// **'Caregiver'**
  String get caregiver;

  /// No description provided for @other.
  ///
  /// In en, this message translates to:
  /// **'Other'**
  String get other;

  /// No description provided for @rightNow.
  ///
  /// In en, this message translates to:
  /// **'Right now'**
  String get rightNow;

  /// No description provided for @notADiagnosisFaceArmOr.
  ///
  /// In en, this message translates to:
  /// **'Not a diagnosis. Face, arm or speech problems: call 999.'**
  String get notADiagnosisFaceArmOr;

  /// No description provided for @noAlertToday.
  ///
  /// In en, this message translates to:
  /// **'No alert today'**
  String get noAlertToday;

  /// No description provided for @takeALook.
  ///
  /// In en, this message translates to:
  /// **'Take a look'**
  String get takeALook;

  /// No description provided for @alert.
  ///
  /// In en, this message translates to:
  /// **'Alert'**
  String get alert;

  /// No description provided for @walkingSlowerThanUsualToday.
  ///
  /// In en, this message translates to:
  /// **'Walking slower than usual today'**
  String get walkingSlowerThanUsualToday;

  /// No description provided for @notADiagnosis.
  ///
  /// In en, this message translates to:
  /// **'Not a diagnosis. '**
  String get notADiagnosis;

  /// No description provided for @setUpGaitsafe.
  ///
  /// In en, this message translates to:
  /// **'Set up GaitSafe'**
  String get setUpGaitsafe;

  /// No description provided for @walksAreWatchedOnceBothSteps.
  ///
  /// In en, this message translates to:
  /// **'Walks are watched once both steps are done.'**
  String get walksAreWatchedOnceBothSteps;

  /// No description provided for @afterThePersonIsAdded.
  ///
  /// In en, this message translates to:
  /// **'After the person is added'**
  String get afterThePersonIsAdded;

  /// No description provided for @pastDays.
  ///
  /// In en, this message translates to:
  /// **'Past days'**
  String get pastDays;

  /// No description provided for @pickAnotherDate.
  ///
  /// In en, this message translates to:
  /// **'Pick another date'**
  String get pickAnotherDate;

  /// No description provided for @dateShowPastDays.
  ///
  /// In en, this message translates to:
  /// **'{date}, show past days'**
  String dateShowPastDays(Object date);

  /// No description provided for @bigSwayOnThe1042.
  ///
  /// In en, this message translates to:
  /// **'Big sway on the 10:42 walk'**
  String get bigSwayOnThe1042;

  /// No description provided for @viewRecording.
  ///
  /// In en, this message translates to:
  /// **'View recording'**
  String get viewRecording;

  /// No description provided for @openAlert.
  ///
  /// In en, this message translates to:
  /// **'Open alert'**
  String get openAlert;

  /// No description provided for @heSFine.
  ///
  /// In en, this message translates to:
  /// **'He\'s fine'**
  String get heSFine;

  /// No description provided for @walkingDifferentFromUsualToday.
  ///
  /// In en, this message translates to:
  /// **'Walking different from usual today'**
  String get walkingDifferentFromUsualToday;

  /// No description provided for @walkingDiffersFromHealthyAdultsToday.
  ///
  /// In en, this message translates to:
  /// **'Walking differs from healthy adults today (not compared with his own yet)'**
  String get walkingDiffersFromHealthyAdultsToday;

  /// No description provided for @colonMetrics.
  ///
  /// In en, this message translates to:
  /// **': {metrics}'**
  String colonMetrics(Object metrics);

  /// No description provided for @daysToCheck.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 day to check on him} other{{n} days to check on him}}'**
  String daysToCheck(int n);

  /// No description provided for @daysToLook.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 day to look at} other{{n} days to look at}}'**
  String daysToLook(int n);

  /// No description provided for @bigSwayThisWeek.
  ///
  /// In en, this message translates to:
  /// **'Big sway this week'**
  String get bigSwayThisWeek;

  /// No description provided for @possibleFallThisWeek.
  ///
  /// In en, this message translates to:
  /// **'Possible fall this week'**
  String get possibleFallThisWeek;

  /// No description provided for @fallAndSwayThisWeek.
  ///
  /// In en, this message translates to:
  /// **'Possible fall and big sway this week'**
  String get fallAndSwayThisWeek;

  /// No description provided for @walkingChangeThisWeek.
  ///
  /// In en, this message translates to:
  /// **'Walking change this week'**
  String get walkingChangeThisWeek;

  /// No description provided for @noAlert.
  ///
  /// In en, this message translates to:
  /// **'No alert'**
  String get noAlert;

  /// No description provided for @noAlertThisWeek.
  ///
  /// In en, this message translates to:
  /// **'No alert this week'**
  String get noAlertThisWeek;

  /// No description provided for @t1DayToLookAt.
  ///
  /// In en, this message translates to:
  /// **'1 day to look at'**
  String get t1DayToLookAt;

  /// No description provided for @paceLowerThanUsualToday.
  ///
  /// In en, this message translates to:
  /// **'Pace lower than usual today'**
  String get paceLowerThanUsualToday;

  /// No description provided for @t1WalkToCheck.
  ///
  /// In en, this message translates to:
  /// **'1 walk to check'**
  String get t1WalkToCheck;

  /// No description provided for @bigSwayToday.
  ///
  /// In en, this message translates to:
  /// **'Big sway today'**
  String get bigSwayToday;

  /// No description provided for @noWalkingChangeThisWeek.
  ///
  /// In en, this message translates to:
  /// **'No walking change this week'**
  String get noWalkingChangeThisWeek;

  /// No description provided for @thisWeek.
  ///
  /// In en, this message translates to:
  /// **'This week'**
  String get thisWeek;

  /// No description provided for @days.
  ///
  /// In en, this message translates to:
  /// **'days'**
  String get days;

  /// No description provided for @nothingFlagged.
  ///
  /// In en, this message translates to:
  /// **'nothing flagged'**
  String get nothingFlagged;

  /// No description provided for @takeALook2.
  ///
  /// In en, this message translates to:
  /// **'take a look'**
  String get takeALook2;

  /// No description provided for @checkOnHim2.
  ///
  /// In en, this message translates to:
  /// **'check on him'**
  String get checkOnHim2;

  /// No description provided for @tooFewWalks.
  ///
  /// In en, this message translates to:
  /// **'too few walks'**
  String get tooFewWalks;

  /// No description provided for @todaySWalks.
  ///
  /// In en, this message translates to:
  /// **'Today\'s walks'**
  String get todaySWalks;

  /// No description provided for @walks.
  ///
  /// In en, this message translates to:
  /// **'Walks'**
  String get walks;

  /// No description provided for @nWalks.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 walk} other{{n} walks}}'**
  String nWalks(int n);

  /// No description provided for @seeAll.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get seeAll;

  /// No description provided for @walksAround.
  ///
  /// In en, this message translates to:
  /// **'{n} walks around {time}'**
  String walksAround(Object n, Object time);

  /// No description provided for @pleaseTakeALook.
  ///
  /// In en, this message translates to:
  /// **'Please take a look'**
  String get pleaseTakeALook;

  /// No description provided for @tooFewWalks2.
  ///
  /// In en, this message translates to:
  /// **'Too few walks'**
  String get tooFewWalks2;

  /// No description provided for @todaySAssessment.
  ///
  /// In en, this message translates to:
  /// **'Today\'s assessment'**
  String get todaySAssessment;

  /// No description provided for @dayAssessment.
  ///
  /// In en, this message translates to:
  /// **'Day assessment'**
  String get dayAssessment;

  /// No description provided for @walkingPatternCheck.
  ///
  /// In en, this message translates to:
  /// **'Walking pattern check: {result}'**
  String walkingPatternCheck(Object result);

  /// No description provided for @sway.
  ///
  /// In en, this message translates to:
  /// **'Sway'**
  String get sway;

  /// No description provided for @needsTheHeightAndTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Needs the height and the camera view angle (Profile, Camera), then new walks.'**
  String get needsTheHeightAndTheCamera;

  /// No description provided for @noValueForThisDay.
  ///
  /// In en, this message translates to:
  /// **'No value for this day.'**
  String get noValueForThisDay;

  /// No description provided for @swayCheck.
  ///
  /// In en, this message translates to:
  /// **'Sway check'**
  String get swayCheck;

  /// No description provided for @theSwayCheckComparesEachWalk.
  ///
  /// In en, this message translates to:
  /// **'The sway check compares each walk with his usual sway.'**
  String get theSwayCheckComparesEachWalk;

  /// No description provided for @itStartsOnceTheAppHas.
  ///
  /// In en, this message translates to:
  /// **'It starts once the app has seen enough of his walks. Until then it cannot say anything.'**
  String get itStartsOnceTheAppHas;

  /// No description provided for @notEnoughData.
  ///
  /// In en, this message translates to:
  /// **'Not enough data'**
  String get notEnoughData;

  /// No description provided for @t12Am.
  ///
  /// In en, this message translates to:
  /// **'12 am'**
  String get t12Am;

  /// No description provided for @t6Am.
  ///
  /// In en, this message translates to:
  /// **'6 am'**
  String get t6Am;

  /// No description provided for @noon.
  ///
  /// In en, this message translates to:
  /// **'Noon'**
  String get noon;

  /// No description provided for @t6Pm.
  ///
  /// In en, this message translates to:
  /// **'6 pm'**
  String get t6Pm;

  /// No description provided for @midnight.
  ///
  /// In en, this message translates to:
  /// **'Midnight'**
  String get midnight;

  /// No description provided for @listSep.
  ///
  /// In en, this message translates to:
  /// **', '**
  String get listSep;

  /// No description provided for @cadence.
  ///
  /// In en, this message translates to:
  /// **'Cadence'**
  String get cadence;

  /// No description provided for @strideTime.
  ///
  /// In en, this message translates to:
  /// **'Stride time'**
  String get strideTime;

  /// No description provided for @stanceLeft.
  ///
  /// In en, this message translates to:
  /// **'Stance left'**
  String get stanceLeft;

  /// No description provided for @stanceRight.
  ///
  /// In en, this message translates to:
  /// **'Stance right'**
  String get stanceRight;

  /// No description provided for @leftRight.
  ///
  /// In en, this message translates to:
  /// **'Left / right'**
  String get leftRight;

  /// No description provided for @variability.
  ///
  /// In en, this message translates to:
  /// **'Variability'**
  String get variability;

  /// No description provided for @speed.
  ///
  /// In en, this message translates to:
  /// **'Speed'**
  String get speed;

  /// No description provided for @strideLength.
  ///
  /// In en, this message translates to:
  /// **'Stride length'**
  String get strideLength;

  /// No description provided for @stepWidth.
  ///
  /// In en, this message translates to:
  /// **'Step width'**
  String get stepWidth;

  /// No description provided for @min.
  ///
  /// In en, this message translates to:
  /// **'/min'**
  String get min;

  /// No description provided for @stepsMin.
  ///
  /// In en, this message translates to:
  /// **'steps/min'**
  String get stepsMin;

  /// No description provided for @mS.
  ///
  /// In en, this message translates to:
  /// **'s'**
  String get mS;

  /// No description provided for @mSeconds.
  ///
  /// In en, this message translates to:
  /// **'seconds'**
  String get mSeconds;

  /// No description provided for @torsoLengths.
  ///
  /// In en, this message translates to:
  /// **'torso lengths'**
  String get torsoLengths;

  /// No description provided for @mM.
  ///
  /// In en, this message translates to:
  /// **'m'**
  String get mM;

  /// No description provided for @mSEstimate.
  ///
  /// In en, this message translates to:
  /// **'m/s, estimate'**
  String get mSEstimate;

  /// No description provided for @mEstimate.
  ///
  /// In en, this message translates to:
  /// **'m, estimate'**
  String get mEstimate;

  /// No description provided for @mEstimateNotAccurate.
  ///
  /// In en, this message translates to:
  /// **'m, estimate, not accurate'**
  String get mEstimateNotAccurate;

  /// No description provided for @mLower.
  ///
  /// In en, this message translates to:
  /// **'lower'**
  String get mLower;

  /// No description provided for @mHigher.
  ///
  /// In en, this message translates to:
  /// **'higher'**
  String get mHigher;

  /// No description provided for @mSlower.
  ///
  /// In en, this message translates to:
  /// **'slower'**
  String get mSlower;

  /// No description provided for @mFaster.
  ///
  /// In en, this message translates to:
  /// **'faster'**
  String get mFaster;

  /// No description provided for @mLess.
  ///
  /// In en, this message translates to:
  /// **'less'**
  String get mLess;

  /// No description provided for @mMore.
  ///
  /// In en, this message translates to:
  /// **'more'**
  String get mMore;

  /// No description provided for @mQuicker.
  ///
  /// In en, this message translates to:
  /// **'quicker'**
  String get mQuicker;

  /// No description provided for @mSteadier.
  ///
  /// In en, this message translates to:
  /// **'steadier'**
  String get mSteadier;

  /// No description provided for @mMoreUneven.
  ///
  /// In en, this message translates to:
  /// **'more uneven'**
  String get mMoreUneven;

  /// No description provided for @insideHisUsualRange.
  ///
  /// In en, this message translates to:
  /// **'Inside his usual range'**
  String get insideHisUsualRange;

  /// No description provided for @hisUsualRangeIsNotKnown.
  ///
  /// In en, this message translates to:
  /// **'His usual range is not known yet'**
  String get hisUsualRangeIsNotKnown;

  /// No description provided for @steadyThisWeek.
  ///
  /// In en, this message translates to:
  /// **'Steady this week'**
  String get steadyThisWeek;

  /// No description provided for @shareOfEachStepWithThe.
  ///
  /// In en, this message translates to:
  /// **'Share of each step with the foot on the ground'**
  String get shareOfEachStepWithThe;

  /// No description provided for @t100MeansBothSidesTake.
  ///
  /// In en, this message translates to:
  /// **'1.00 means both sides take the same time'**
  String get t100MeansBothSidesTake;

  /// No description provided for @doNotRelyOnThisNumber.
  ///
  /// In en, this message translates to:
  /// **'Do not rely on this number'**
  String get doNotRelyOnThisNumber;

  /// No description provided for @howManyStepsHeTakesIn.
  ///
  /// In en, this message translates to:
  /// **'How many steps he takes in a minute.'**
  String get howManyStepsHeTakesIn;

  /// No description provided for @howFarHisUpperBodyMoves.
  ///
  /// In en, this message translates to:
  /// **'How far his upper body moves from side to side on a walk, in torso lengths. Sway alerts use a separate check that compares each walk with his own earlier walks.'**
  String get howFarHisUpperBodyMoves;

  /// No description provided for @theTimeForTwoStepsOne.
  ///
  /// In en, this message translates to:
  /// **'The time for two steps, one with each foot.'**
  String get theTimeForTwoStepsOne;

  /// No description provided for @howLongEachFootStaysOn.
  ///
  /// In en, this message translates to:
  /// **'How long each foot stays on the ground during a step.'**
  String get howLongEachFootStaysOn;

  /// No description provided for @howMuchOfEachStepHis.
  ///
  /// In en, this message translates to:
  /// **'How much of each step his right foot stays on the floor.'**
  String get howMuchOfEachStepHis;

  /// No description provided for @fromTheCameraTheTimeThe.
  ///
  /// In en, this message translates to:
  /// **'From the camera, the time the right foot is still on the floor in each step. Front-view values are rough (about 6-10 points off in the lab check).'**
  String get fromTheCameraTheTimeThe;

  /// No description provided for @comparesTheTimeOfHisLeft.
  ///
  /// In en, this message translates to:
  /// **'Compares the time of his left and right steps: 1.00 means both sides take the same time.'**
  String get comparesTheTimeOfHisLeft;

  /// No description provided for @howMuchTheTimeOfEach.
  ///
  /// In en, this message translates to:
  /// **'How much the time of each stride changes during a walk.'**
  String get howMuchTheTimeOfEach;

  /// No description provided for @howFastHeWalks.
  ///
  /// In en, this message translates to:
  /// **'How fast he walks.'**
  String get howFastHeWalks;

  /// No description provided for @theDistanceCoveredInTwoSteps.
  ///
  /// In en, this message translates to:
  /// **'The distance covered in two steps.'**
  String get theDistanceCoveredInTwoSteps;

  /// No description provided for @howFarApartHisFeetAre.
  ///
  /// In en, this message translates to:
  /// **'How far apart his feet are from side to side.'**
  String get howFarApartHisFeetAre;

  /// No description provided for @notShownThisValueIsToo.
  ///
  /// In en, this message translates to:
  /// **'Not shown: this value is too rough to compare.'**
  String get notShownThisValueIsToo;

  /// No description provided for @aRoughEstimateFromHisHeight.
  ///
  /// In en, this message translates to:
  /// **'A rough estimate from his height. One camera often gets this wrong.'**
  String get aRoughEstimateFromHisHeight;

  /// No description provided for @fromTheFrontCameraFrontValues.
  ///
  /// In en, this message translates to:
  /// **'From the front camera. Front values are a guide: they are not yet checked against a lab measurement.'**
  String get fromTheFrontCameraFrontValues;

  /// No description provided for @fromTheFrontCameraFrontValues2.
  ///
  /// In en, this message translates to:
  /// **'From the front camera. Front values are a guide: they are not yet checked against a lab measurement. Treat this as a rough value.'**
  String get fromTheFrontCameraFrontValues2;

  /// No description provided for @anEstimateFromHisHeightAnd.
  ///
  /// In en, this message translates to:
  /// **'An estimate from his height and the camera. It is not an exact measurement.'**
  String get anEstimateFromHisHeightAnd;

  /// No description provided for @notKnownYet.
  ///
  /// In en, this message translates to:
  /// **'Not known yet'**
  String get notKnownYet;

  /// No description provided for @notKnownYetHisUsualRange.
  ///
  /// In en, this message translates to:
  /// **'Not known yet: his usual range appears after more days of walks.'**
  String get notKnownYetHisUsualRange;

  /// No description provided for @t101To109StepsAMinute.
  ///
  /// In en, this message translates to:
  /// **'101 to 109 steps a minute.'**
  String get t101To109StepsAMinute;

  /// No description provided for @t012To015.
  ///
  /// In en, this message translates to:
  /// **'0.12 to 0.15.'**
  String get t012To015;

  /// No description provided for @t109To119Seconds.
  ///
  /// In en, this message translates to:
  /// **'1.09 to 1.19 seconds.'**
  String get t109To119Seconds;

  /// No description provided for @t60To63Percent.
  ///
  /// In en, this message translates to:
  /// **'60 to 63 percent.'**
  String get t60To63Percent;

  /// No description provided for @t100To104.
  ///
  /// In en, this message translates to:
  /// **'1.00 to 1.04.'**
  String get t100To104;

  /// No description provided for @t22To34Percent.
  ///
  /// In en, this message translates to:
  /// **'2.2 to 3.4 percent.'**
  String get t22To34Percent;

  /// No description provided for @about09To10.
  ///
  /// In en, this message translates to:
  /// **'About 0.9 to 1.0 metres a second.'**
  String get about09To10;

  /// No description provided for @about10To12.
  ///
  /// In en, this message translates to:
  /// **'About 1.0 to 1.2 metres.'**
  String get about10To12;

  /// No description provided for @towardsCamera.
  ///
  /// In en, this message translates to:
  /// **'Towards camera'**
  String get towardsCamera;

  /// No description provided for @awayFromCamera.
  ///
  /// In en, this message translates to:
  /// **'Away from camera'**
  String get awayFromCamera;

  /// No description provided for @frontView.
  ///
  /// In en, this message translates to:
  /// **'Front view'**
  String get frontView;

  /// No description provided for @sideView.
  ///
  /// In en, this message translates to:
  /// **'Side view'**
  String get sideView;

  /// No description provided for @thisWk.
  ///
  /// In en, this message translates to:
  /// **'This wk'**
  String get thisWk;

  /// No description provided for @watchingForWalks.
  ///
  /// In en, this message translates to:
  /// **'Watching for walks'**
  String get watchingForWalks;

  /// No description provided for @idle.
  ///
  /// In en, this message translates to:
  /// **'Idle'**
  String get idle;

  /// No description provided for @recordingAWalk.
  ///
  /// In en, this message translates to:
  /// **'Recording a walk'**
  String get recordingAWalk;

  /// No description provided for @uploadingAWalk.
  ///
  /// In en, this message translates to:
  /// **'Uploading a walk'**
  String get uploadingAWalk;

  /// No description provided for @showingTheLivePicture.
  ///
  /// In en, this message translates to:
  /// **'Showing the live picture'**
  String get showingTheLivePicture;

  /// No description provided for @notResponding.
  ///
  /// In en, this message translates to:
  /// **'Not responding'**
  String get notResponding;

  /// No description provided for @notConnectedYet.
  ///
  /// In en, this message translates to:
  /// **'Not connected yet'**
  String get notConnectedYet;

  /// No description provided for @couldNotUpdate.
  ///
  /// In en, this message translates to:
  /// **'Could not update. Showing data from {when}.'**
  String couldNotUpdate(Object when);

  /// No description provided for @updatingShowing.
  ///
  /// In en, this message translates to:
  /// **'Updating… showing data from {when}.'**
  String updatingShowing(Object when);

  /// No description provided for @never2.
  ///
  /// In en, this message translates to:
  /// **'never'**
  String get never2;

  /// No description provided for @justNow.
  ///
  /// In en, this message translates to:
  /// **'just now'**
  String get justNow;

  /// No description provided for @minAgo.
  ///
  /// In en, this message translates to:
  /// **'{n} min ago'**
  String minAgo(Object n);

  /// No description provided for @hoursAgo.
  ///
  /// In en, this message translates to:
  /// **'{n} h ago'**
  String hoursAgo(Object n);

  /// No description provided for @cameraOn.
  ///
  /// In en, this message translates to:
  /// **'Camera on'**
  String get cameraOn;

  /// No description provided for @cameraOnLastSeen.
  ///
  /// In en, this message translates to:
  /// **'Camera on, last seen {when}'**
  String cameraOnLastSeen(Object when);

  /// No description provided for @walksAreNotSeenUntilA.
  ///
  /// In en, this message translates to:
  /// **'Walks are not seen until a camera is in contact.'**
  String get walksAreNotSeenUntilA;

  /// No description provided for @sinceNotSeen.
  ///
  /// In en, this message translates to:
  /// **'Since {when}. Walks after that are not seen.'**
  String sinceNotSeen(Object when);

  /// No description provided for @whenTheCameraStopsSending.
  ///
  /// In en, this message translates to:
  /// **'When the camera stops sending'**
  String get whenTheCameraStopsSending;

  /// No description provided for @keptForAShortTimeThen.
  ///
  /// In en, this message translates to:
  /// **'Kept for a short time, then deleted'**
  String get keptForAShortTimeThen;

  /// No description provided for @deletedAfterEachWalkIsAnalysed.
  ///
  /// In en, this message translates to:
  /// **'Deleted after each walk is analysed'**
  String get deletedAfterEachWalkIsAnalysed;

  /// No description provided for @today.
  ///
  /// In en, this message translates to:
  /// **'Today'**
  String get today;

  /// No description provided for @yesterday.
  ///
  /// In en, this message translates to:
  /// **'Yesterday'**
  String get yesterday;

  /// No description provided for @earlier.
  ///
  /// In en, this message translates to:
  /// **'Earlier'**
  String get earlier;

  /// No description provided for @noContactSeconds.
  ///
  /// In en, this message translates to:
  /// **'No contact for {n} seconds'**
  String noContactSeconds(Object n);

  /// No description provided for @noContactMinutes.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{No contact for 1 minute} other{No contact for {n} minutes}}'**
  String noContactMinutes(int n);

  /// No description provided for @keptHours.
  ///
  /// In en, this message translates to:
  /// **'Kept for {n} hours, then deleted'**
  String keptHours(Object n);

  /// No description provided for @keptDays.
  ///
  /// In en, this message translates to:
  /// **'Kept for {n} days, then deleted'**
  String keptDays(Object n);

  /// No description provided for @analysed.
  ///
  /// In en, this message translates to:
  /// **'Analysed'**
  String get analysed;

  /// No description provided for @tooShort.
  ///
  /// In en, this message translates to:
  /// **'Too short'**
  String get tooShort;

  /// No description provided for @bigSway.
  ///
  /// In en, this message translates to:
  /// **'Big sway'**
  String get bigSway;

  /// No description provided for @possibleFall.
  ///
  /// In en, this message translates to:
  /// **'Possible fall'**
  String get possibleFall;

  /// No description provided for @noWalksOnThisDay.
  ///
  /// In en, this message translates to:
  /// **'No walks on this day.'**
  String get noWalksOnThisDay;

  /// No description provided for @dateStrides.
  ///
  /// In en, this message translates to:
  /// **'{date}, {n} strides'**
  String dateStrides(Object date, Object n);

  /// No description provided for @watchThisWalk.
  ///
  /// In en, this message translates to:
  /// **'Watch this walk.'**
  String get watchThisWalk;

  /// No description provided for @tooShortToMeasure.
  ///
  /// In en, this message translates to:
  /// **'Too short to measure.'**
  String get tooShortToMeasure;

  /// No description provided for @metricWhatMeans.
  ///
  /// In en, this message translates to:
  /// **'{metric}: what this means'**
  String metricWhatMeans(Object metric);

  /// No description provided for @lowerThanUsual.
  ///
  /// In en, this message translates to:
  /// **'Lower than usual'**
  String get lowerThanUsual;

  /// No description provided for @higherThanUsual.
  ///
  /// In en, this message translates to:
  /// **'Higher than usual'**
  String get higherThanUsual;

  /// No description provided for @estimate.
  ///
  /// In en, this message translates to:
  /// **'Estimate'**
  String get estimate;

  /// No description provided for @notAccurate.
  ///
  /// In en, this message translates to:
  /// **'Not accurate'**
  String get notAccurate;

  /// No description provided for @t100Even.
  ///
  /// In en, this message translates to:
  /// **'1.00 = even'**
  String get t100Even;

  /// No description provided for @closeToEven.
  ///
  /// In en, this message translates to:
  /// **'Close to even'**
  String get closeToEven;

  /// No description provided for @roughValue.
  ///
  /// In en, this message translates to:
  /// **'Rough value'**
  String get roughValue;

  /// No description provided for @usualRange.
  ///
  /// In en, this message translates to:
  /// **'Usual range'**
  String get usualRange;

  /// No description provided for @belowHisUsualRange.
  ///
  /// In en, this message translates to:
  /// **'Below his usual range'**
  String get belowHisUsualRange;

  /// No description provided for @aboveHisUsualRange.
  ///
  /// In en, this message translates to:
  /// **'Above his usual range'**
  String get aboveHisUsualRange;

  /// No description provided for @last7Days.
  ///
  /// In en, this message translates to:
  /// **'Last 7 days'**
  String get last7Days;

  /// No description provided for @last30Days.
  ///
  /// In en, this message translates to:
  /// **'Last 30 days'**
  String get last30Days;

  /// No description provided for @t7Days.
  ///
  /// In en, this message translates to:
  /// **'7 days'**
  String get t7Days;

  /// No description provided for @t30Days.
  ///
  /// In en, this message translates to:
  /// **'30 days'**
  String get t30Days;

  /// No description provided for @whatItMeans.
  ///
  /// In en, this message translates to:
  /// **'What it means'**
  String get whatItMeans;

  /// No description provided for @howItIsMeasured.
  ///
  /// In en, this message translates to:
  /// **'How it is measured'**
  String get howItIsMeasured;

  /// No description provided for @footDown.
  ///
  /// In en, this message translates to:
  /// **'Foot down {n}%'**
  String footDown(Object n);

  /// No description provided for @footInAir.
  ///
  /// In en, this message translates to:
  /// **'Foot in the air {n}%'**
  String footInAir(Object n);

  /// No description provided for @hisLeftAndRightStepsTake.
  ///
  /// In en, this message translates to:
  /// **'His left and right steps take about the same time.'**
  String get hisLeftAndRightStepsTake;

  /// No description provided for @oneSideLonger.
  ///
  /// In en, this message translates to:
  /// **'One side\'s steps take {n} % longer than the other\'s.'**
  String oneSideLonger(Object n);

  /// No description provided for @analysis.
  ///
  /// In en, this message translates to:
  /// **'Analysis'**
  String get analysis;

  /// No description provided for @noWalksYet.
  ///
  /// In en, this message translates to:
  /// **'No walks yet'**
  String get noWalksYet;

  /// No description provided for @trendsAppearHereOnceTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Trends appear here once the camera has seen walks.'**
  String get trendsAppearHereOnceTheCamera;

  /// No description provided for @trend.
  ///
  /// In en, this message translates to:
  /// **'Trend'**
  String get trend;

  /// No description provided for @unitAverage.
  ///
  /// In en, this message translates to:
  /// **'{unit}, average'**
  String unitAverage(Object unit);

  /// No description provided for @couldNotLoadTheYearTap.
  ///
  /// In en, this message translates to:
  /// **'Could not load the year. Tap Year to try again.'**
  String get couldNotLoadTheYearTap;

  /// No description provided for @loadingTheYear.
  ///
  /// In en, this message translates to:
  /// **'Loading the year…'**
  String get loadingTheYear;

  /// No description provided for @couldNotLoadTheTrendsPull.
  ///
  /// In en, this message translates to:
  /// **'Could not load the trends. Pull down to try again.'**
  String get couldNotLoadTheTrendsPull;

  /// No description provided for @loadingTheTrends.
  ///
  /// In en, this message translates to:
  /// **'Loading the trends…'**
  String get loadingTheTrends;

  /// No description provided for @last30Summary.
  ///
  /// In en, this message translates to:
  /// **'{clear} days nothing flagged, {look} to look at, {check} to check on him, {few} too few walks'**
  String last30Summary(Object clear, Object look, Object check, Object few);

  /// No description provided for @tooFew.
  ///
  /// In en, this message translates to:
  /// **'too few'**
  String get tooFew;

  /// No description provided for @recentDays.
  ///
  /// In en, this message translates to:
  /// **'Recent days'**
  String get recentDays;

  /// No description provided for @days2.
  ///
  /// In en, this message translates to:
  /// **'Days'**
  String get days2;

  /// No description provided for @week.
  ///
  /// In en, this message translates to:
  /// **'Week'**
  String get week;

  /// No description provided for @month.
  ///
  /// In en, this message translates to:
  /// **'Month'**
  String get month;

  /// No description provided for @year.
  ///
  /// In en, this message translates to:
  /// **'Year'**
  String get year;

  /// No description provided for @couldNotLoadTryAgain.
  ///
  /// In en, this message translates to:
  /// **'Could not load. Try again.'**
  String get couldNotLoadTryAgain;

  /// No description provided for @back.
  ///
  /// In en, this message translates to:
  /// **'Back'**
  String get back;

  /// No description provided for @pleaseWait.
  ///
  /// In en, this message translates to:
  /// **'{text}, please wait'**
  String pleaseWait(Object text);

  /// No description provided for @showPassword.
  ///
  /// In en, this message translates to:
  /// **'Show password'**
  String get showPassword;

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @aboutWord.
  ///
  /// In en, this message translates to:
  /// **'about '**
  String get aboutWord;

  /// No description provided for @home.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get home;

  /// No description provided for @weekOf.
  ///
  /// In en, this message translates to:
  /// **'Week of {d}'**
  String weekOf(Object d);

  /// No description provided for @noWalksInThisPeriodYet.
  ///
  /// In en, this message translates to:
  /// **'No walks in this period yet.'**
  String get noWalksInThisPeriodYet;

  /// No description provided for @trendFromTo.
  ///
  /// In en, this message translates to:
  /// **'Trend from {first} to {last}, {n} values between {low} and {high}'**
  String trendFromTo(
    Object first,
    Object last,
    Object n,
    Object low,
    Object high,
  );

  /// No description provided for @theRecordingOfThisWalkIs.
  ///
  /// In en, this message translates to:
  /// **'The recording of this walk is not kept.'**
  String get theRecordingOfThisWalkIs;

  /// No description provided for @couldNotLoadTheRecordingCheck.
  ///
  /// In en, this message translates to:
  /// **'Could not load the recording. Check the connection and try again.'**
  String get couldNotLoadTheRecordingCheck;

  /// No description provided for @walkRecording.
  ///
  /// In en, this message translates to:
  /// **'Walk recording'**
  String get walkRecording;

  /// No description provided for @loadingTheRecording.
  ///
  /// In en, this message translates to:
  /// **'Loading the recording…'**
  String get loadingTheRecording;

  /// No description provided for @playerPosition.
  ///
  /// In en, this message translates to:
  /// **'{at} of {total}, as filmed by the camera'**
  String playerPosition(Object at, Object total);

  /// No description provided for @playAgain.
  ///
  /// In en, this message translates to:
  /// **'Play again'**
  String get playAgain;

  /// No description provided for @onlyTheFamilyCanWatchIt.
  ///
  /// In en, this message translates to:
  /// **'Only the family can watch it. Nothing is saved on this phone.'**
  String get onlyTheFamilyCanWatchIt;

  /// No description provided for @snapshotFromTheCorridorCameraPlaceholder.
  ///
  /// In en, this message translates to:
  /// **'Snapshot from the corridor camera (placeholder picture). Play the recording'**
  String get snapshotFromTheCorridorCameraPlaceholder;

  /// No description provided for @allowNearbyDevicesForGaitsafeAi.
  ///
  /// In en, this message translates to:
  /// **'Allow \"Nearby devices\" for GaitSafe AI to find the camera.'**
  String get allowNearbyDevicesForGaitsafeAi;

  /// No description provided for @turnOnBluetoothToFindThe.
  ///
  /// In en, this message translates to:
  /// **'Turn on Bluetooth to find the camera.'**
  String get turnOnBluetoothToFindThe;

  /// No description provided for @turnOnLocationToFindThe.
  ///
  /// In en, this message translates to:
  /// **'Turn on Location to find the camera (older Android).'**
  String get turnOnLocationToFindThe;

  /// No description provided for @thisPhoneCannotUseBluetoothHere.
  ///
  /// In en, this message translates to:
  /// **'This phone cannot use Bluetooth here.'**
  String get thisPhoneCannotUseBluetoothHere;

  /// No description provided for @settingsNotReached.
  ///
  /// In en, this message translates to:
  /// **'The settings did not reach the camera over Bluetooth ({error}).'**
  String settingsNotReached(Object error);

  /// No description provided for @bluetoothSearchStoppedTryAgain.
  ///
  /// In en, this message translates to:
  /// **'Bluetooth search stopped. Try again.'**
  String get bluetoothSearchStoppedTryAgain;

  /// No description provided for @couldNotConnectCamera.
  ///
  /// In en, this message translates to:
  /// **'Could not connect to the camera ({error}). Hold its button for 5 s again, then search.'**
  String couldNotConnectCamera(Object error);

  /// No description provided for @bluetoothError.
  ///
  /// In en, this message translates to:
  /// **'Bluetooth error: {error}'**
  String bluetoothError(Object error);

  /// No description provided for @wifiWrongPassword.
  ///
  /// In en, this message translates to:
  /// **'The camera could not join \"{ssid}\": the password was not accepted.'**
  String wifiWrongPassword(Object ssid);

  /// No description provided for @wifiFull.
  ///
  /// In en, this message translates to:
  /// **'\"{ssid}\" is full: too many devices are connected. Raise its device limit or disconnect one, then try again.'**
  String wifiFull(Object ssid);

  /// No description provided for @wifiOther.
  ///
  /// In en, this message translates to:
  /// **'The camera could not join \"{ssid}\". It works only with 2.4 GHz home Wi-Fi with a password; try again closer to the router.'**
  String wifiOther(Object ssid);

  /// No description provided for @wifiNotFound.
  ///
  /// In en, this message translates to:
  /// **'The camera cannot see \"{ssid}\" any more. Move it closer to the router.'**
  String wifiNotFound(Object ssid);

  /// No description provided for @gaitsafeAiDidNotAcceptThe.
  ///
  /// In en, this message translates to:
  /// **'GaitSafe AI did not accept the camera. Add the camera again.'**
  String get gaitsafeAiDidNotAcceptThe;

  /// No description provided for @cannotReachServer.
  ///
  /// In en, this message translates to:
  /// **'The camera joined \"{ssid}\" but cannot reach GaitSafe AI. Check that this Wi-Fi has internet, then try again.'**
  String cannotReachServer(Object ssid);

  /// No description provided for @cannotReachComputer.
  ///
  /// In en, this message translates to:
  /// **'The camera joined \"{ssid}\" but cannot reach {api}. That computer must be on the same Wi-Fi.'**
  String cannotReachComputer(Object ssid, Object api);

  /// No description provided for @theCameraDidNotUnderstandThe.
  ///
  /// In en, this message translates to:
  /// **'The camera did not understand the settings. Try again.'**
  String get theCameraDidNotUnderstandThe;

  /// No description provided for @noAnswerFromTheCameraIf.
  ///
  /// In en, this message translates to:
  /// **'No answer from the camera. If its light turned green it is bound; otherwise try again.'**
  String get noAnswerFromTheCameraIf;

  /// No description provided for @bindName.
  ///
  /// In en, this message translates to:
  /// **'Bind {name}'**
  String bindName(Object name);

  /// No description provided for @connectingToTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Connecting to the camera…'**
  String get connectingToTheCamera;

  /// No description provided for @theCameraIsConnectingToThe.
  ///
  /// In en, this message translates to:
  /// **'The camera is connecting to the Wi-Fi (up to 30 s)…'**
  String get theCameraIsConnectingToThe;

  /// No description provided for @boundTheCameraRestartsAndShows.
  ///
  /// In en, this message translates to:
  /// **'Bound. The camera restarts and shows as online in about 30 s.'**
  String get boundTheCameraRestartsAndShows;

  /// No description provided for @done.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get done;

  /// No description provided for @holdTheButtonOnTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Hold the button on the camera for 5 seconds, until its light blinks blue. Keep this phone near it.'**
  String get holdTheButtonOnTheCamera;

  /// No description provided for @searching.
  ///
  /// In en, this message translates to:
  /// **'Searching…'**
  String get searching;

  /// No description provided for @tapToBind.
  ///
  /// In en, this message translates to:
  /// **'Tap to bind'**
  String get tapToBind;

  /// No description provided for @searchForTheCamera.
  ///
  /// In en, this message translates to:
  /// **'Search for the camera'**
  String get searchForTheCamera;

  /// No description provided for @chooseTheHomeWiFiFor.
  ///
  /// In en, this message translates to:
  /// **'Choose the home Wi-Fi for the camera. The password goes only to the camera; it is not saved.'**
  String get chooseTheHomeWiFiFor;

  /// No description provided for @theCameraSeesNoWiFi.
  ///
  /// In en, this message translates to:
  /// **'The camera sees no Wi-Fi'**
  String get theCameraSeesNoWiFi;

  /// No description provided for @needsASignInNotSupported.
  ///
  /// In en, this message translates to:
  /// **'Needs a sign-in: not supported'**
  String get needsASignInNotSupported;

  /// No description provided for @strong.
  ///
  /// In en, this message translates to:
  /// **'Strong'**
  String get strong;

  /// No description provided for @fair.
  ///
  /// In en, this message translates to:
  /// **'Fair'**
  String get fair;

  /// No description provided for @weak.
  ///
  /// In en, this message translates to:
  /// **'Weak'**
  String get weak;

  /// No description provided for @wiFiPassword.
  ///
  /// In en, this message translates to:
  /// **'Wi-Fi password'**
  String get wiFiPassword;

  /// No description provided for @passwordOf.
  ///
  /// In en, this message translates to:
  /// **'Password of {ssid}'**
  String passwordOf(Object ssid);

  /// No description provided for @bindCamera.
  ///
  /// In en, this message translates to:
  /// **'Bind camera'**
  String get bindCamera;

  /// No description provided for @cannotConnectServer.
  ///
  /// In en, this message translates to:
  /// **'Cannot connect to GaitSafe AI.'**
  String get cannotConnectServer;

  /// No description provided for @checkPluggedIn.
  ///
  /// In en, this message translates to:
  /// **'Check that it is plugged in and its Wi-Fi is on.'**
  String get checkPluggedIn;

  /// No description provided for @offlineOpenAgain.
  ///
  /// In en, this message translates to:
  /// **'{check} When the camera shows Online again, open the picture again.'**
  String offlineOpenAgain(Object check);

  /// No description provided for @theCameraIsOffline.
  ///
  /// In en, this message translates to:
  /// **'The camera is offline'**
  String get theCameraIsOffline;

  /// No description provided for @checkThePhoneSInternetConnection.
  ///
  /// In en, this message translates to:
  /// **'Check the phone\'s internet connection.'**
  String get checkThePhoneSInternetConnection;

  /// No description provided for @theCameraHasNotSentA.
  ///
  /// In en, this message translates to:
  /// **'The camera has not sent a picture'**
  String get theCameraHasNotSentA;

  /// No description provided for @turningOnThePicture.
  ///
  /// In en, this message translates to:
  /// **'Turning on the picture…'**
  String get turningOnThePicture;

  /// No description provided for @cameraPicture.
  ///
  /// In en, this message translates to:
  /// **'Camera picture'**
  String get cameraPicture;

  /// No description provided for @livePictureHelp.
  ///
  /// In en, this message translates to:
  /// **'Live picture for aiming the camera; walks are not recorded while it is open. Nothing is saved, and it stops when you leave.'**
  String get livePictureHelp;

  /// No description provided for @connecting.
  ///
  /// In en, this message translates to:
  /// **'Connecting'**
  String get connecting;

  /// No description provided for @gettingTodaySWalks.
  ///
  /// In en, this message translates to:
  /// **'Getting today\'s walks'**
  String get gettingTodaySWalks;

  /// No description provided for @almostReady.
  ///
  /// In en, this message translates to:
  /// **'Almost ready'**
  String get almostReady;

  /// No description provided for @ready.
  ///
  /// In en, this message translates to:
  /// **'Ready'**
  String get ready;

  /// No description provided for @loading.
  ///
  /// In en, this message translates to:
  /// **'Loading'**
  String get loading;

  /// No description provided for @notReceived.
  ///
  /// In en, this message translates to:
  /// **'Not received'**
  String get notReceived;

  /// No description provided for @theCameraDidNotSendThis.
  ///
  /// In en, this message translates to:
  /// **'The camera did not send this walk in full, so it could not be analysed.'**
  String get theCameraDidNotSendThis;

  /// No description provided for @differsFromTheWalkingOfHealthy.
  ///
  /// In en, this message translates to:
  /// **'Differs from the walking of healthy adults (not compared with his own walking yet).'**
  String get differsFromTheWalkingOfHealthy;

  /// No description provided for @differentFromHisUsualWalking.
  ///
  /// In en, this message translates to:
  /// **'Different from his usual walking'**
  String get differentFromHisUsualWalking;

  /// No description provided for @fallVideoReady.
  ///
  /// In en, this message translates to:
  /// **'Fall video ready'**
  String get fallVideoReady;

  /// No description provided for @cameraBackOn.
  ///
  /// In en, this message translates to:
  /// **'Camera back on'**
  String get cameraBackOn;

  /// No description provided for @dailyWalkingCheck.
  ///
  /// In en, this message translates to:
  /// **'Daily walking check'**
  String get dailyWalkingCheck;

  /// No description provided for @swayedMoreSummary.
  ///
  /// In en, this message translates to:
  /// **'Swayed more than usual on a walk (score {score}, usual up to {limit})'**
  String swayedMoreSummary(Object score, Object limit);

  /// No description provided for @thisIsAnEstimateSoIt.
  ///
  /// In en, this message translates to:
  /// **'This is an estimate, so it is not compared with his usual.'**
  String get thisIsAnEstimateSoIt;

  /// No description provided for @aboutRange.
  ///
  /// In en, this message translates to:
  /// **'About {lo} to {hi} {unit}.'**
  String aboutRange(Object lo, Object hi, Object unit);

  /// No description provided for @notKnownYetDays.
  ///
  /// In en, this message translates to:
  /// **'Not known yet: his usual range appears after {needed} days of walks ({sofar} so far).'**
  String notKnownYetDays(Object needed, Object sofar);

  /// No description provided for @upTo.
  ///
  /// In en, this message translates to:
  /// **'up to {limit}'**
  String upTo(Object limit);

  /// No description provided for @analysing.
  ///
  /// In en, this message translates to:
  /// **'Analysing'**
  String get analysing;

  /// No description provided for @thisWalkIsStillBeingReceived.
  ///
  /// In en, this message translates to:
  /// **'This walk is still being received or analysed.'**
  String get thisWalkIsStillBeingReceived;

  /// No description provided for @notAnalysed.
  ///
  /// In en, this message translates to:
  /// **'Not analysed'**
  String get notAnalysed;

  /// No description provided for @thisWalkCouldNotBeAnalysed.
  ///
  /// In en, this message translates to:
  /// **'This walk could not be analysed.'**
  String get thisWalkCouldNotBeAnalysed;

  /// No description provided for @notMeasured.
  ///
  /// In en, this message translates to:
  /// **'Not measured'**
  String get notMeasured;

  /// No description provided for @thisWalkDidNotPassThe.
  ///
  /// In en, this message translates to:
  /// **'This walk did not pass the quality check.'**
  String get thisWalkDidNotPassThe;

  /// No description provided for @tooLong.
  ///
  /// In en, this message translates to:
  /// **'Too long'**
  String get tooLong;

  /// No description provided for @lowFrameRate.
  ///
  /// In en, this message translates to:
  /// **'Choppy video'**
  String get lowFrameRate;

  /// No description provided for @noOneSeen.
  ///
  /// In en, this message translates to:
  /// **'No one seen'**
  String get noOneSeen;

  /// No description provided for @bodyOutOfView.
  ///
  /// In en, this message translates to:
  /// **'Body out of view'**
  String get bodyOutOfView;

  /// No description provided for @bodyUnclear.
  ///
  /// In en, this message translates to:
  /// **'Body unclear'**
  String get bodyUnclear;

  /// No description provided for @legsUnclear.
  ///
  /// In en, this message translates to:
  /// **'Legs unclear'**
  String get legsUnclear;

  /// No description provided for @noClearView.
  ///
  /// In en, this message translates to:
  /// **'No clear view'**
  String get noClearView;

  /// No description provided for @tooDark.
  ///
  /// In en, this message translates to:
  /// **'Too dark'**
  String get tooDark;

  /// No description provided for @tooBright.
  ///
  /// In en, this message translates to:
  /// **'Too bright'**
  String get tooBright;

  /// No description provided for @stepTime.
  ///
  /// In en, this message translates to:
  /// **'Step time'**
  String get stepTime;

  /// No description provided for @dayFlagged.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{Flagged, 1 walk} other{Flagged, {n} walks}}'**
  String dayFlagged(int n);

  /// No description provided for @dayFlaggedSoFar.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{Flagged, 1 walk so far} other{Flagged, {n} walks so far}}'**
  String dayFlaggedSoFar(int n);

  /// No description provided for @dayNoFlag.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{No flag raised, 1 walk} other{No flag raised, {n} walks}}'**
  String dayNoFlag(int n);

  /// No description provided for @dayNoFlagSoFar.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{No flag raised, 1 walk so far} other{No flag raised, {n} walks so far}}'**
  String dayNoFlagSoFar(int n);

  /// No description provided for @dayNotAssessed.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{Not assessed: too few usable steps that day (1 walk)} other{Not assessed: too few usable steps that day ({n} walks)}}'**
  String dayNotAssessed(int n);

  /// No description provided for @dayNotAssessedYet.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{Not assessed yet: too few usable steps (1 walk so far). A few more walks towards the camera are needed} other{Not assessed yet: too few usable steps ({n} walks so far). A few more walks towards the camera are needed}}'**
  String dayNotAssessedYet(int n);

  /// No description provided for @swayNoteEarlier.
  ///
  /// In en, this message translates to:
  /// **'He swayed more on this walk than on any of his earlier walks. The sway check is new and can be wrong. This is not a diagnosis.'**
  String get swayNoteEarlier;

  /// No description provided for @swayNoteEarlierAt.
  ///
  /// In en, this message translates to:
  /// **'He swayed more on this walk ({sec} s in) than on any of his earlier walks. The sway check is new and can be wrong. This is not a diagnosis.'**
  String swayNoteEarlierAt(Object sec);

  /// No description provided for @swayNoteLast.
  ///
  /// In en, this message translates to:
  /// **'He swayed more on this walk than on any of his last {n} walks. The sway check is new and can be wrong. This is not a diagnosis.'**
  String swayNoteLast(Object n);

  /// No description provided for @swayNoteLastAt.
  ///
  /// In en, this message translates to:
  /// **'He swayed more on this walk ({sec} s in) than on any of his last {n} walks. The sway check is new and can be wrong. This is not a diagnosis.'**
  String swayNoteLastAt(Object sec, Object n);

  /// No description provided for @fullStop.
  ///
  /// In en, this message translates to:
  /// **'.'**
  String get fullStop;

  /// Tag shown on every page of the sample build (main_demo.dart)
  ///
  /// In en, this message translates to:
  /// **'Sample data'**
  String get sampleData;

  /// No description provided for @fallWhatToDo.
  ///
  /// In en, this message translates to:
  /// **'Call or visit him now. Ask whether he can get up and whether he is hurt.'**
  String get fallWhatToDo;

  /// No description provided for @fallCall999.
  ///
  /// In en, this message translates to:
  /// **'If he cannot get up, is hurt or does not answer: call 999 now.'**
  String get fallCall999;

  /// No description provided for @noResult.
  ///
  /// In en, this message translates to:
  /// **'No result'**
  String get noResult;

  /// No description provided for @usualRangeNotKnownYet.
  ///
  /// In en, this message translates to:
  /// **'Usual range not known yet'**
  String get usualRangeNotKnownYet;

  /// No description provided for @fewStridesNote.
  ///
  /// In en, this message translates to:
  /// **'Only {n} strides on this walk: too few to judge it on its own. Read these numbers as rough; the day\'s result puts all of the day\'s walks together.'**
  String fewStridesNote(int n);

  /// No description provided for @fewDaysNote.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{Only 1 day in this period has a value.} other{Only {n} days in this period have a value.}}'**
  String fewDaysNote(int n);
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'zh'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'zh':
      return AppLocalizationsZh();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
