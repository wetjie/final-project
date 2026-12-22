// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Chinese (`zh`).
class AppLocalizationsZh extends AppLocalizations {
  AppLocalizationsZh([String locale = 'zh']) : super(locale);

  @override
  String get notifications => '通知';

  @override
  String get markAllRead => '全部标为已读';

  @override
  String get noNotificationsYet => '还没有通知';

  @override
  String get more => '更多';

  @override
  String get checked => '已查看';

  @override
  String get unread => '未读';

  @override
  String groupAndTime(Object group, Object time) {
    return '$group $time';
  }

  @override
  String get whatToDo => '该怎么做';

  @override
  String get callOrVisitHimAndAsk => '打电话或去看看他，问问他感觉怎么样。';

  @override
  String get askHimHowHeIsFeeling => '问问他今天感觉怎么样。';

  @override
  String get checkThatTheCameraIsPlugged => '检查摄像头是否插着电，Wi-Fi 是否开着。';

  @override
  String get nothingToDoWalksAreWatched => '不用做什么：又在看步行了。';

  @override
  String get nothingToDoThisIsThe => '不用做什么。这是当天的结果，供你参考。';

  @override
  String get faceDroopingArmWeaknessOrSlurred => '脸部下垂、手臂无力或说话含糊：请立即拨打 999。';

  @override
  String get thisIsNotADiagnosisThe => '这不是诊断。本应用无法发现中风，跌倒提醒也可能漏掉跌倒。';

  @override
  String get youCheckedOnHim => '你已关心过他';

  @override
  String get iCheckedHeSFine => '我看过了，他没事';

  @override
  String get seeTheWalks => '查看步行';

  @override
  String get getTheCameraBack => '让摄像头恢复';

  @override
  String get close => '关闭';

  @override
  String get theVideoWillAppearHereOnce => '摄像头上传这次步行后，录像会出现在这里，通常 1-2 分钟内。';

  @override
  String get noRecordingBelongsToThisAlert => '这条提醒没有录像。';

  @override
  String get watchTheWalkToSeeWhether => '看看这次步行，确认他是否没事。';

  @override
  String get watch => '观看';

  @override
  String walkAt(Object time) {
    return '$time 的步行';
  }

  @override
  String get thisRecordingWasDeletedAfter7 => '这段录像已在 7 天后删除。';

  @override
  String get alertRecordingsAreOff => '提醒录像已关闭。';

  @override
  String get settings => '设置';

  @override
  String recordingOfWalk(Object time) {
    return '$time 步行的录像';
  }

  @override
  String get deletedAfter7Days => '7 天后删除';

  @override
  String timeWalk(Object time) {
    return '$time 的步行';
  }

  @override
  String get pause => '暂停';

  @override
  String get play => '播放';

  @override
  String get placeholderPictureTheRealRecordingPlays => '示意图。真实录像会在这里播放。';

  @override
  String get sidewaysSway => '左右摇晃';

  @override
  String get thisWalk => '这次步行';

  @override
  String get swayCheckThisWalk => '摇晃检查，这次步行';

  @override
  String get hisUsual => '他平常';

  @override
  String get hisHighestBefore => '他以前最高';

  @override
  String get thisWalkIsFarAboveHis => '这次步行远高于他平常的范围';

  @override
  String get t1CheckTheCameraHasPower => '1. 检查摄像头有没有电。';

  @override
  String get t2CheckTheWiFiAt => '2. 检查家里的 Wi-Fi 是否开着。';

  @override
  String get t3UnplugTheCameraAndPlug => '3. 拔掉摄像头电源，再插回去。';

  @override
  String get thePictureIsNoLongerKept => '这张图片已不再保留。';

  @override
  String get pictureWhenTheFallWasSeen => '发现跌倒时的图片';

  @override
  String lastContactWhen(Object when) {
    return '上次联系 $when';
  }

  @override
  String get lastContactSample => '上次联系 2 分钟前';

  @override
  String get lastContactSample2 => '上次联系 10:50';

  @override
  String get online => '在线';

  @override
  String get offline => '离线';

  @override
  String get profile => '我的';

  @override
  String get edit => '编辑';

  @override
  String get whoYouLookAfter => '你照顾的人';

  @override
  String get addThePersonYouLookAfter => '添加你照顾的人';

  @override
  String ageYears(Object age) {
    return '$age 岁';
  }

  @override
  String heightCm(Object height) {
    return '$height 厘米';
  }

  @override
  String get morePeople => '更多人';

  @override
  String get switchPerson => '切换人';

  @override
  String get addAPerson => '添加一个人';

  @override
  String get camera => '摄像头';

  @override
  String get addACamera => '添加摄像头';

  @override
  String get familyWhoGetAlerts => '收到提醒的家人';

  @override
  String get you => '你';

  @override
  String get invited => '已邀请';

  @override
  String get addAFamilyMember => '添加家人';

  @override
  String get alertsLanguagePrivacyAccount => '提醒、语言、隐私、账户';

  @override
  String get aboutTheseResults => '关于这些结果';

  @override
  String get logOut => '要退出登录吗？';

  @override
  String get youWillStopSeeingAlertsOn => '这部手机将不再收到提醒。';

  @override
  String get logOut2 => '退出登录';

  @override
  String get editProfile => '编辑资料';

  @override
  String get yourName => '你的名字';

  @override
  String get fullName => '全名';

  @override
  String get email => '电子邮件';

  @override
  String get phoneOptional => '电话（可不填）';

  @override
  String get youAreHisOrHer => '你是他/她的';

  @override
  String get chooseOne => '选一个';

  @override
  String get save => '保存';

  @override
  String get saved => '已保存';

  @override
  String get enterAName => '请输入名字。';

  @override
  String addedName(Object name) {
    return '已添加 $name';
  }

  @override
  String get thisPerson => '这个人';

  @override
  String removeNameQ(Object name) {
    return '要移除 $name 吗？';
  }

  @override
  String removePersonBody(Object name) {
    return '如果还有别的家人照顾 $name，只会移除你，他们的资料都保留。如果只有你一个人，$name 以及所有步行、提醒和摄像头都会被删除，且无法恢复。';
  }

  @override
  String get remove => '移除';

  @override
  String removedName(Object name) {
    return '已移除 $name';
  }

  @override
  String get name => '名字';

  @override
  String get eGPapa => '例如：爸爸';

  @override
  String get age => '年龄';

  @override
  String get eG72 => '例如：72';

  @override
  String get gender => '性别';

  @override
  String get choose => '选择';

  @override
  String get heightCm2 => '身高（厘米）';

  @override
  String get eG165 => '例如：165';

  @override
  String get heightLetsTheAppEstimateWalking => '有了身高，应用可以估计步行速度和步幅。';

  @override
  String get add => '添加';

  @override
  String get removeFromMyFamily => '从我的家人中移除';

  @override
  String get theCameraHasNotReportedYet => '摄像头还没有回报';

  @override
  String get cameraWatchingForWalks => '摄像头：正在留意步行';

  @override
  String get cameraNotWatching => '摄像头：没有在留意';

  @override
  String get waitingForTheCamera => '正在等摄像头…';

  @override
  String get theCameraWillFollowWhenIt => '摄像头重新上线后会跟着改';

  @override
  String get bindAgain => '要重新绑定吗？';

  @override
  String get theCameraGetsANewKey => '摄像头会拿到新的钥匙，在通过蓝牙绑定之前不会再发送步行。';

  @override
  String get continueText => '继续';

  @override
  String get status => '状态';

  @override
  String get lastContact => '上次联系';

  @override
  String get never => '从未';

  @override
  String get t2MinAgo => '2 分钟前';

  @override
  String get place => '位置';

  @override
  String get now => '现在';

  @override
  String get estimatedFromWhenItLastCalled => '根据它上次联系的时间估计';

  @override
  String get watchForWalks => '留意步行';

  @override
  String get bindAgain2 => '重新绑定';

  @override
  String get moveItToANewWi => '换到新的 Wi-Fi';

  @override
  String get livePicture => '实时画面';

  @override
  String get toAimTheCamera => '用来对准摄像头';

  @override
  String get cameraViewAngleDegrees => '摄像头视角（度）';

  @override
  String get topToBottomOfThePicture => '画面从上到下';

  @override
  String get viewAngleHelp =>
      '加上身高，新的步行就能估计速度和步幅。测量方法：站在 D 米外，记下刚好占满画面的高度 H；视角 = 2 × atan(H ÷ 2D)。';

  @override
  String get saveAngle => '保存角度';

  @override
  String get enterTheAngleInDegrees => '请输入角度（度）。';

  @override
  String get savedNewWalksWillUseIt => '已保存。新的步行会用它。';

  @override
  String get cameraNotWorking => '摄像头不工作？';

  @override
  String get removeCamera => '移除摄像头';

  @override
  String get removeCamera2 => '要移除摄像头吗？';

  @override
  String get newWalksWillNotBeSeen => '之后的步行将不会被看到。';

  @override
  String get plugTheCameraInNearWhere => '把摄像头插在他平常走路的地方附近，然后给它取个名字。';

  @override
  String get cameraName => '摄像头名称';

  @override
  String get eGLivingRoomCamera => '例如：客厅摄像头';

  @override
  String get eGLivingRoom => '例如：客厅';

  @override
  String get addCamera => '添加摄像头';

  @override
  String get giveTheCameraANameFirst => '请先给摄像头取个名字。';

  @override
  String get addFamilyHelp =>
      '对方需要先安装 GaitSafe AI 并注册自己的账户。输入对方注册用的电子邮件，之后对方也能看到步行并收到提醒。';

  @override
  String get nameExampleCom => 'name@example.com';

  @override
  String get addToFamily => '加入家人';

  @override
  String get enterAnEmailAddress => '请输入电子邮件地址。';

  @override
  String get addedToYourFamily => '已加入你的家人';

  @override
  String get noOneIsAddedInThis => '这个示例中不会添加任何人。';

  @override
  String noAccountYet(Object email) {
    return '$email 还没有 GaitSafe AI 账户。请对方安装应用并注册，然后在这里添加。';
  }

  @override
  String get theyAreAlreadyInYourFamily => '对方已经是你的家人了。';

  @override
  String get alerts => '提醒';

  @override
  String get alertsOnThisPhone => '这部手机的提醒';

  @override
  String get checkOnHim => '关心他';

  @override
  String get bigSwayOnAWalk => '步行时摇晃很大';

  @override
  String get walkingChanged => '走路有变化';

  @override
  String get dailyCheck => '每日检查';

  @override
  String get cameraOff => '摄像头离线';

  @override
  String get display => '显示';

  @override
  String get language => '语言';

  @override
  String get textSize => '文字大小';

  @override
  String get privacy => '隐私';

  @override
  String get walkRecordings => '步行录像';

  @override
  String get howYourDataIsUsed => '你的数据如何使用';

  @override
  String get account => '账户';

  @override
  String get changePassword => '更改密码';

  @override
  String get deleteAccount => '删除账户';

  @override
  String get deleteAccount2 => '要删除账户吗？';

  @override
  String get yourAccountAndWalkHistoryWill => '你的账户和步行记录都会被删除，且无法恢复。';

  @override
  String get delete => '删除';

  @override
  String get about => '关于';

  @override
  String get appVersion => '应用版本';

  @override
  String get currentPassword => '当前密码';

  @override
  String get yourPassword => '你的密码';

  @override
  String get newPassword => '新密码';

  @override
  String get atLeast8Characters => '至少 8 个字符';

  @override
  String get newPasswordAgain => '再输入一次新密码';

  @override
  String get typeItAgain => '再输入一次';

  @override
  String get enterYourCurrentPassword => '请输入当前密码。';

  @override
  String get useAtLeast8Characters => '请至少用 8 个字符。';

  @override
  String get theTwoNewPasswordsDoNot => '两次输入的新密码不一样。';

  @override
  String get nothingIsSavedInThisSample => '这个示例不会保存任何东西。';

  @override
  String get passwordChanged => '密码已更改';

  @override
  String get eachWalkIsRecordedByThe => '每次步行由摄像头录下，再由 GaitSafe AI 在线分析。';

  @override
  String walkRecordingsText(Object text) {
    return '步行录像：$text。';
  }

  @override
  String get onlyFamilyOnThisAccountCan => '只有这个账户里的家人能看到结果。';

  @override
  String get theAppLooksForChangesIn => '应用会留意他走路方式的变化，在值得关心他的时候告诉你。';

  @override
  String get itIsNotADiagnosisIt =>
      '这不是诊断。它不能发现、预测或排除中风。跌倒提醒是新功能，可能漏掉跌倒：测试中，它发现了大约十分之九的模拟跌倒，并对大约十分之四的其他动作误报。';

  @override
  String get numbersThatStartWithAboutAre =>
      '以“约”开头的数字是估计值。正面摄像头的数值只供参考，不是准确的测量。';

  @override
  String get standard => '标准';

  @override
  String get large => '大';

  @override
  String get largest => '最大';

  @override
  String get male => '男';

  @override
  String get female => '女';

  @override
  String get enterYourName => '请输入你的名字。';

  @override
  String get enterAValidEmailAddress => '请输入有效的电子邮件地址。';

  @override
  String get useAtLeast8CharactersFor => '密码请至少用 8 个字符。';

  @override
  String get enterAPhoneNumberWith7 => '请输入 7 到 15 位数字的电话号码，或者不填。';

  @override
  String get gaitsafeAiLogo => 'GaitSafe AI 标志';

  @override
  String get knowHowYourLovedOneIs => '每天了解你家人走路的情况。';

  @override
  String get password => '密码';

  @override
  String get logIn => '登录';

  @override
  String get forgotPassword => '忘记密码？';

  @override
  String get resetPassword => '重设密码';

  @override
  String get resetPasswordIntro => '输入你注册时用的电子邮件，我们会寄 6 位数验证码给你。';

  @override
  String get emailMeACode => '寄验证码给我';

  @override
  String resetCodeSent(Object email) {
    return '如果 $email 有账号，验证码已经寄出，15 分钟内有效。没收到的话，请看看垃圾邮件。';
  }

  @override
  String get resetCode => '验证码';

  @override
  String get sixDigitCode => '6 位数验证码';

  @override
  String get setNewPassword => '设定新密码';

  @override
  String get sendANewCode => '重新寄验证码';

  @override
  String get enterTheCodeFromEmail => '请输入邮件里的 6 位数验证码。';

  @override
  String get resetCodeWrong => '验证码不对或已经过期。请再检查一次，或重新寄验证码。';

  @override
  String get resetEmailUnavailable => '现在没办法寄出验证码，请稍后再试。';

  @override
  String get resetNeedsServer => '这个示范版没有服务器，不能寄验证码。';

  @override
  String get passwordChangedSignIn => '密码已更改，请用新密码登录。';

  @override
  String get ok => '好';

  @override
  String get newHere => '第一次用？';

  @override
  String get createAnAccount => '创建账户';

  @override
  String stepOf2(Object step) {
    return '第 $step 步，共 2 步';
  }

  @override
  String get aboutYou => '关于你';

  @override
  String get youWillGetTheAlerts => '你会收到提醒。';

  @override
  String get next => '下一步';

  @override
  String get alreadyHaveAnAccount => '已经有账户？';

  @override
  String get thePersonTheCameraWillWatch => '摄像头会看的那个人。';

  @override
  String get ageOptional => '年龄（可不填）';

  @override
  String get genderOptional => '性别（可不填）';

  @override
  String get heightCmOptional => '身高（厘米，可不填）';

  @override
  String get createAccount => '创建账户';

  @override
  String get skipForNow => '先跳过';

  @override
  String get youCanAddThePersonLater => '你可以之后在“我的”里添加这个人。';

  @override
  String get sonOrDaughter => '儿子或女儿';

  @override
  String get spouse => '配偶';

  @override
  String get caregiver => '照顾者';

  @override
  String get other => '其他';

  @override
  String get rightNow => '现在';

  @override
  String get notADiagnosisFaceArmOr => '这不是诊断。脸部、手臂或说话有问题：请拨打 999。';

  @override
  String get noAlertToday => '今天没有提醒';

  @override
  String get takeALook => '看一看';

  @override
  String get alert => '提醒';

  @override
  String get walkingSlowerThanUsualToday => '今天走得比平常慢';

  @override
  String get notADiagnosis => '这不是诊断。';

  @override
  String get setUpGaitsafe => '设置 GaitSafe';

  @override
  String get walksAreWatchedOnceBothSteps => '两步都完成后，就会开始看步行。';

  @override
  String get afterThePersonIsAdded => '先添加这个人';

  @override
  String get pastDays => '过去几天';

  @override
  String get pickAnotherDate => '选择其他日期';

  @override
  String dateShowPastDays(Object date) {
    return '$date，查看过去几天';
  }

  @override
  String get bigSwayOnThe1042 => '10:42 的步行摇晃很大';

  @override
  String get viewRecording => '看录像';

  @override
  String get openAlert => '打开提醒';

  @override
  String get heSFine => '他没事';

  @override
  String get walkingDifferentFromUsualToday => '今天走路和平常不一样';

  @override
  String get walkingDiffersFromHealthyAdultsToday =>
      '今天走路和健康成年人不一样（还没有和他自己的比较）';

  @override
  String colonMetrics(Object metrics) {
    return '：$metrics';
  }

  @override
  String daysToCheck(int n) {
    return '$n 天需要关心他';
  }

  @override
  String daysToLook(int n) {
    return '$n 天需要看一看';
  }

  @override
  String get bigSwayThisWeek => '这周摇晃很大';

  @override
  String get possibleFallThisWeek => '这周可能跌倒';

  @override
  String get fallAndSwayThisWeek => '这周可能跌倒，也摇晃很大';

  @override
  String get walkingChangeThisWeek => '这周走路有变化';

  @override
  String get noAlert => '没有提醒';

  @override
  String get noAlertThisWeek => '这周没有提醒';

  @override
  String get t1DayToLookAt => '1 天需要看一看';

  @override
  String get paceLowerThanUsualToday => '今天步频比平常低';

  @override
  String get t1WalkToCheck => '1 次步行需要关心';

  @override
  String get bigSwayToday => '今天摇晃很大';

  @override
  String get noWalkingChangeThisWeek => '这周走路没有变化';

  @override
  String get thisWeek => '这周';

  @override
  String get days => '天';

  @override
  String get nothingFlagged => '未发现需要注意的地方';

  @override
  String get takeALook2 => '看一看';

  @override
  String get checkOnHim2 => '关心他';

  @override
  String get tooFewWalks => '步行太少';

  @override
  String get todaySWalks => '今天的步行';

  @override
  String get walks => '步行';

  @override
  String nWalks(int n) {
    return '$n 次步行';
  }

  @override
  String get seeAll => '全部';

  @override
  String walksAround(Object n, Object time) {
    return '$time 左右 $n 次步行';
  }

  @override
  String get pleaseTakeALook => '请看一看';

  @override
  String get tooFewWalks2 => '步行太少';

  @override
  String get todaySAssessment => '今天的评估';

  @override
  String get dayAssessment => '当天评估';

  @override
  String walkingPatternCheck(Object result) {
    return '步态模式检查：$result';
  }

  @override
  String get sway => '摇晃';

  @override
  String get needsTheHeightAndTheCamera => '需要身高和摄像头视角（我的 → 摄像头），然后等新的步行。';

  @override
  String get noValueForThisDay => '这天没有数值。';

  @override
  String get swayCheck => '摇晃检查';

  @override
  String get theSwayCheckComparesEachWalk => '摇晃检查会把每次步行和他平常的摇晃比较。';

  @override
  String get itStartsOnceTheAppHas => '要等应用看过他足够多的步行后才开始。在那之前，它无法给出任何判断。';

  @override
  String get notEnoughData => '数据不够';

  @override
  String get t12Am => '0 点';

  @override
  String get t6Am => '6 点';

  @override
  String get noon => '中午';

  @override
  String get t6Pm => '18 点';

  @override
  String get midnight => '午夜';

  @override
  String get listSep => '、';

  @override
  String get cadence => '步频';

  @override
  String get strideTime => '跨步时间';

  @override
  String get stanceLeft => '左脚支撑';

  @override
  String get stanceRight => '右脚支撑';

  @override
  String get leftRight => '左右对比';

  @override
  String get variability => '变异度';

  @override
  String get speed => '速度';

  @override
  String get strideLength => '步幅';

  @override
  String get stepWidth => '步宽';

  @override
  String get min => '/分钟';

  @override
  String get stepsMin => '步/分钟';

  @override
  String get mS => '秒';

  @override
  String get mSeconds => '秒';

  @override
  String get torsoLengths => '躯干长度';

  @override
  String get mM => '米';

  @override
  String get mSEstimate => 'm/s，估计';

  @override
  String get mEstimate => '米，估计';

  @override
  String get mEstimateNotAccurate => '米，估计，不准确';

  @override
  String get mLower => '较低';

  @override
  String get mHigher => '较高';

  @override
  String get mSlower => '较慢';

  @override
  String get mFaster => '较快';

  @override
  String get mLess => '较少';

  @override
  String get mMore => '较多';

  @override
  String get mQuicker => '较快';

  @override
  String get mSteadier => '较稳';

  @override
  String get mMoreUneven => '较不均匀';

  @override
  String get insideHisUsualRange => '在他平常的范围内';

  @override
  String get hisUsualRangeIsNotKnown => '还不知道他平常的范围';

  @override
  String get steadyThisWeek => '这周平稳';

  @override
  String get shareOfEachStepWithThe => '每一步中脚着地所占的比例';

  @override
  String get t100MeansBothSidesTake => '1.00 表示两边用时一样';

  @override
  String get doNotRelyOnThisNumber => '不要依赖这个数字';

  @override
  String get howManyStepsHeTakesIn => '他一分钟走多少步。';

  @override
  String get howFarHisUpperBodyMoves =>
      '步行时他上半身左右移动的幅度，以躯干长度计。摇晃提醒用另外的检查，把每次步行和他自己以前的步行比较。';

  @override
  String get theTimeForTwoStepsOne => '走两步（左右脚各一步）所用的时间。';

  @override
  String get howLongEachFootStaysOn => '每一步中脚停留在地面上的时间。';

  @override
  String get howMuchOfEachStepHis => '每一步中他右脚停在地面上的比例。';

  @override
  String get fromTheCameraTheTimeThe =>
      '由摄像头测出每一步中右脚仍在地面上的时间。正面数值比较粗略（实验室核对时相差约 6-10 个百分点）。';

  @override
  String get comparesTheTimeOfHisLeft => '比较他左右两步的时间：1.00 表示两边用时一样。';

  @override
  String get howMuchTheTimeOfEach => '一次步行中每一步的时间变化有多大。';

  @override
  String get howFastHeWalks => '他走得多快。';

  @override
  String get theDistanceCoveredInTwoSteps => '走两步的距离。';

  @override
  String get howFarApartHisFeetAre => '他两脚左右之间的距离。';

  @override
  String get notShownThisValueIsToo => '不显示：这个数值太粗略，无法比较。';

  @override
  String get aRoughEstimateFromHisHeight => '根据他身高的粗略估计。单个摄像头常常算错。';

  @override
  String get fromTheFrontCameraFrontValues => '来自正面摄像头。正面数值只供参考：还没有和实验室测量核对过。';

  @override
  String get fromTheFrontCameraFrontValues2 =>
      '来自正面摄像头。正面数值只供参考：还没有和实验室测量核对过。请当作粗略数值。';

  @override
  String get anEstimateFromHisHeightAnd => '根据他的身高和摄像头估计，不是准确的测量。';

  @override
  String get notKnownYet => '还不知道';

  @override
  String get notKnownYetHisUsualRange => '还不知道：多走几天后，就会出现他平常的范围。';

  @override
  String get t101To109StepsAMinute => '每分钟 101 到 109 步。';

  @override
  String get t012To015 => '0.12 到 0.15。';

  @override
  String get t109To119Seconds => '1.09 到 1.19 秒。';

  @override
  String get t60To63Percent => '60% 到 63%。';

  @override
  String get t100To104 => '1.00 到 1.04。';

  @override
  String get t22To34Percent => '2.2% 到 3.4%。';

  @override
  String get about09To10 => '约每秒 0.9 到 1.0 米。';

  @override
  String get about10To12 => '约 1.0 到 1.2 米。';

  @override
  String get towardsCamera => '走向摄像头';

  @override
  String get awayFromCamera => '背向摄像头';

  @override
  String get frontView => '正面';

  @override
  String get sideView => '侧面';

  @override
  String get thisWk => '本周';

  @override
  String get watchingForWalks => '正在留意步行';

  @override
  String get idle => '待机';

  @override
  String get recordingAWalk => '正在录步行';

  @override
  String get uploadingAWalk => '正在上传步行';

  @override
  String get showingTheLivePicture => '正在显示实时画面';

  @override
  String get notResponding => '没有回应';

  @override
  String get notConnectedYet => '还没连接过';

  @override
  String couldNotUpdate(Object when) {
    return '无法更新。显示的是 $when 的数据。';
  }

  @override
  String updatingShowing(Object when) {
    return '正在更新…显示的是 $when 的数据。';
  }

  @override
  String get never2 => '从未';

  @override
  String get justNow => '刚刚';

  @override
  String minAgo(Object n) {
    return '$n 分钟前';
  }

  @override
  String hoursAgo(Object n) {
    return '$n 小时前';
  }

  @override
  String get cameraOn => '摄像头在线';

  @override
  String cameraOnLastSeen(Object when) {
    return '摄像头在线，上次联系 $when';
  }

  @override
  String get walksAreNotSeenUntilA => '摄像头联系上之前，看不到步行。';

  @override
  String sinceNotSeen(Object when) {
    return '从 $when 起。之后的步行看不到。';
  }

  @override
  String get whenTheCameraStopsSending => '摄像头停止发送时';

  @override
  String get keptForAShortTimeThen => '保留一小段时间，然后删除';

  @override
  String get deletedAfterEachWalkIsAnalysed => '每次步行分析完就删除';

  @override
  String get today => '今天';

  @override
  String get yesterday => '昨天';

  @override
  String get earlier => '更早';

  @override
  String noContactSeconds(Object n) {
    return '$n 秒没有联系';
  }

  @override
  String noContactMinutes(int n) {
    return '$n 分钟没有联系';
  }

  @override
  String keptHours(Object n) {
    return '保留 $n 小时，然后删除';
  }

  @override
  String keptDays(Object n) {
    return '保留 $n 天，然后删除';
  }

  @override
  String get analysed => '已分析';

  @override
  String get tooShort => '太短';

  @override
  String get bigSway => '摇晃很大';

  @override
  String get possibleFall => '可能跌倒';

  @override
  String get noWalksOnThisDay => '这天没有步行。';

  @override
  String dateStrides(Object date, Object n) {
    return '$date，$n 步';
  }

  @override
  String get watchThisWalk => '看看这次步行。';

  @override
  String get tooShortToMeasure => '太短，无法测量。';

  @override
  String metricWhatMeans(Object metric) {
    return '$metric：这是什么意思';
  }

  @override
  String get lowerThanUsual => '比平常低';

  @override
  String get higherThanUsual => '比平常高';

  @override
  String get estimate => '估计值';

  @override
  String get notAccurate => '不准确';

  @override
  String get t100Even => '1.00 = 一样';

  @override
  String get closeToEven => '接近一样';

  @override
  String get roughValue => '粗略数值';

  @override
  String get usualRange => '平常范围';

  @override
  String get belowHisUsualRange => '低于他平常的范围';

  @override
  String get aboveHisUsualRange => '高于他平常的范围';

  @override
  String get last7Days => '过去 7 天';

  @override
  String get last30Days => '过去 30 天';

  @override
  String get t7Days => '7 天';

  @override
  String get t30Days => '30 天';

  @override
  String get whatItMeans => '是什么意思';

  @override
  String get howItIsMeasured => '怎么测量';

  @override
  String footDown(Object n) {
    return '脚着地 $n%';
  }

  @override
  String footInAir(Object n) {
    return '脚离地 $n%';
  }

  @override
  String get hisLeftAndRightStepsTake => '他左右两步用的时间差不多。';

  @override
  String oneSideLonger(Object n) {
    return '一边的步子比另一边多用 $n% 的时间。';
  }

  @override
  String get analysis => '分析';

  @override
  String get noWalksYet => '还没有步行';

  @override
  String get trendsAppearHereOnceTheCamera => '摄像头看到步行后，趋势会出现在这里。';

  @override
  String get trend => '趋势';

  @override
  String unitAverage(Object unit) {
    return '$unit，平均';
  }

  @override
  String get couldNotLoadTheYearTap => '无法载入这一年的数据。点“年”再试一次。';

  @override
  String get loadingTheYear => '正在载入这一年…';

  @override
  String get couldNotLoadTheTrendsPull => '无法载入趋势。往下拉再试一次。';

  @override
  String get loadingTheTrends => '正在载入趋势…';

  @override
  String last30Summary(Object clear, Object look, Object check, Object few) {
    return '$clear 天未发现需要注意的地方，$look 天需要看一看，$check 天需要关心他，$few 天步行太少';
  }

  @override
  String get tooFew => '太少';

  @override
  String get recentDays => '最近几天';

  @override
  String get days2 => '每天';

  @override
  String get week => '周';

  @override
  String get month => '月';

  @override
  String get year => '年';

  @override
  String get couldNotLoadTryAgain => '无法载入。请再试一次。';

  @override
  String get back => '返回';

  @override
  String pleaseWait(Object text) {
    return '$text，请稍候';
  }

  @override
  String get showPassword => '显示密码';

  @override
  String get cancel => '取消';

  @override
  String get aboutWord => '约 ';

  @override
  String get home => '首页';

  @override
  String weekOf(Object d) {
    return '$d 那周';
  }

  @override
  String get noWalksInThisPeriodYet => '这段时间还没有步行。';

  @override
  String trendFromTo(
    Object first,
    Object last,
    Object n,
    Object low,
    Object high,
  ) {
    return '从 $first 到 $last 的趋势，$n 个数值，介于 $low 和 $high 之间';
  }

  @override
  String get theRecordingOfThisWalkIs => '这次步行的录像没有保留。';

  @override
  String get couldNotLoadTheRecordingCheck => '无法载入录像。请检查网络后再试一次。';

  @override
  String get walkRecording => '步行录像';

  @override
  String get loadingTheRecording => '正在载入录像…';

  @override
  String playerPosition(Object at, Object total) {
    return '$at / $total，摄像头拍摄';
  }

  @override
  String get playAgain => '再播放一次';

  @override
  String get onlyTheFamilyCanWatchIt => '只有家人能观看。这部手机上不会保存任何东西。';

  @override
  String get snapshotFromTheCorridorCameraPlaceholder => '走廊摄像头的截图（示意图）。播放录像';

  @override
  String get allowNearbyDevicesForGaitsafeAi =>
      '请允许 GaitSafe AI 使用“附近的设备”来寻找摄像头。';

  @override
  String get turnOnBluetoothToFindThe => '请打开蓝牙来寻找摄像头。';

  @override
  String get turnOnLocationToFindThe => '请打开定位来寻找摄像头（较旧的 Android）。';

  @override
  String get thisPhoneCannotUseBluetoothHere => '这部手机在这里无法使用蓝牙。';

  @override
  String settingsNotReached(Object error) {
    return '设置没有通过蓝牙传到摄像头（$error）。';
  }

  @override
  String get bluetoothSearchStoppedTryAgain => '蓝牙搜索停止了。请再试一次。';

  @override
  String couldNotConnectCamera(Object error) {
    return '无法连接摄像头（$error）。请再按住它的按钮 5 秒，然后搜索。';
  }

  @override
  String bluetoothError(Object error) {
    return '蓝牙错误：$error';
  }

  @override
  String wifiWrongPassword(Object ssid) {
    return '摄像头无法连上“$ssid”：密码不对。';
  }

  @override
  String wifiFull(Object ssid) {
    return '“$ssid”已满：连接的设备太多。请提高设备上限或断开一台，然后再试。';
  }

  @override
  String wifiOther(Object ssid) {
    return '摄像头无法连上“$ssid”。它只能用有密码的 2.4 GHz 家用 Wi-Fi；请靠近路由器再试。';
  }

  @override
  String wifiNotFound(Object ssid) {
    return '摄像头再也看不到“$ssid”。请把它移近路由器。';
  }

  @override
  String get gaitsafeAiDidNotAcceptThe => 'GaitSafe AI 不接受这个摄像头。请重新添加摄像头。';

  @override
  String cannotReachServer(Object ssid) {
    return '摄像头连上了“$ssid”，但连不到 GaitSafe AI。请检查这个 Wi-Fi 能否上网，然后再试。';
  }

  @override
  String cannotReachComputer(Object ssid, Object api) {
    return '摄像头连上了“$ssid”，但连不到 $api。那台电脑必须在同一个 Wi-Fi 上。';
  }

  @override
  String get theCameraDidNotUnderstandThe => '摄像头看不懂这些设置。请再试一次。';

  @override
  String get noAnswerFromTheCameraIf => '摄像头没有回应。如果它的灯变绿，就是绑定好了；否则请再试一次。';

  @override
  String bindName(Object name) {
    return '绑定 $name';
  }

  @override
  String get connectingToTheCamera => '正在连接摄像头…';

  @override
  String get theCameraIsConnectingToThe => '摄像头正在连接 Wi-Fi（最多 30 秒）…';

  @override
  String get boundTheCameraRestartsAndShows => '已绑定。摄像头会重启，大约 30 秒后显示在线。';

  @override
  String get done => '完成';

  @override
  String get holdTheButtonOnTheCamera => '按住摄像头上的按钮 5 秒，直到灯闪蓝色。让这部手机靠近它。';

  @override
  String get searching => '正在搜索…';

  @override
  String get tapToBind => '点一下绑定';

  @override
  String get searchForTheCamera => '搜索摄像头';

  @override
  String get chooseTheHomeWiFiFor => '为摄像头选择家里的 Wi-Fi。密码只会传给摄像头，不会保存。';

  @override
  String get theCameraSeesNoWiFi => '摄像头看不到任何 Wi-Fi';

  @override
  String get needsASignInNotSupported => '需要登录：不支持';

  @override
  String get strong => '强';

  @override
  String get fair => '中';

  @override
  String get weak => '弱';

  @override
  String get wiFiPassword => 'Wi-Fi 密码';

  @override
  String passwordOf(Object ssid) {
    return '$ssid 的密码';
  }

  @override
  String get bindCamera => '绑定摄像头';

  @override
  String get cannotConnectServer => '无法连接 GaitSafe AI。';

  @override
  String get checkPluggedIn => '请检查它是否插着电，Wi-Fi 是否开着。';

  @override
  String offlineOpenAgain(Object check) {
    return '$check摄像头再次显示在线后，请重新打开画面。';
  }

  @override
  String get theCameraIsOffline => '摄像头离线';

  @override
  String get checkThePhoneSInternetConnection => '请检查手机的网络连接。';

  @override
  String get theCameraHasNotSentA => '摄像头还没有发来画面';

  @override
  String get turningOnThePicture => '正在打开画面…';

  @override
  String get cameraPicture => '摄像头画面';

  @override
  String get livePictureHelp => '用来对准摄像头的实时画面；打开时不会录步行。不会保存任何东西，离开就会停止。';

  @override
  String get connecting => '正在连接';

  @override
  String get gettingTodaySWalks => '正在获取今天的步行';

  @override
  String get almostReady => '快好了';

  @override
  String get ready => '好了';

  @override
  String get loading => '正在载入';

  @override
  String get notReceived => '没有收到';

  @override
  String get theCameraDidNotSendThis => '摄像头没有把这次步行完整发过来，所以无法分析。';

  @override
  String get differsFromTheWalkingOfHealthy => '和健康成年人的走路不一样（还没有和他自己的走路比较）。';

  @override
  String get differentFromHisUsualWalking => '和他平常走路不一样';

  @override
  String get fallVideoReady => '跌倒录像已就绪';

  @override
  String get cameraBackOn => '摄像头恢复在线';

  @override
  String get dailyWalkingCheck => '每日步行检查';

  @override
  String swayedMoreSummary(Object score, Object limit) {
    return '一次步行中摇晃比平常多（分数 $score，平常最高 $limit）';
  }

  @override
  String get thisIsAnEstimateSoIt => '这是估计值，所以不和他平常的比较。';

  @override
  String aboutRange(Object lo, Object hi, Object unit) {
    return '约 $lo 到 $hi $unit。';
  }

  @override
  String notKnownYetDays(Object needed, Object sofar) {
    return '还不知道：走满 $needed 天后，就会出现他平常的范围（目前 $sofar 天）。';
  }

  @override
  String upTo(Object limit) {
    return '最高 $limit';
  }

  @override
  String get analysing => '正在分析';

  @override
  String get thisWalkIsStillBeingReceived => '这次步行还在接收或分析中。';

  @override
  String get notAnalysed => '没有分析';

  @override
  String get thisWalkCouldNotBeAnalysed => '这次步行无法分析。';

  @override
  String get notMeasured => '没有测量';

  @override
  String get thisWalkDidNotPassThe => '这次步行没有通过质量检查。';

  @override
  String get tooLong => '太长';

  @override
  String get lowFrameRate => '画面不流畅';

  @override
  String get noOneSeen => '没看到人';

  @override
  String get bodyOutOfView => '身体不在画面内';

  @override
  String get bodyUnclear => '身体看不清';

  @override
  String get legsUnclear => '腿看不清';

  @override
  String get noClearView => '看不清楚';

  @override
  String get tooDark => '太暗';

  @override
  String get tooBright => '太亮';

  @override
  String get stepTime => '单步时间';

  @override
  String dayFlagged(int n) {
    return '被标记，$n 次步行';
  }

  @override
  String dayFlaggedSoFar(int n) {
    return '被标记，目前 $n 次步行';
  }

  @override
  String dayNoFlag(int n) {
    return '未发现需要注意的地方，$n 次步行';
  }

  @override
  String dayNoFlagSoFar(int n) {
    return '未发现需要注意的地方，目前 $n 次步行';
  }

  @override
  String dayNotAssessed(int n) {
    return '没有评估：当天能用的步数太少（$n 次步行）';
  }

  @override
  String dayNotAssessedYet(int n) {
    return '还没评估：能用的步数太少（目前 $n 次步行）。需要再多几次朝摄像头走的步行';
  }

  @override
  String get swayNoteEarlier => '他这次步行摇晃得比以前任何一次都多。摇晃检查是新功能，可能出错。这不是诊断。';

  @override
  String swayNoteEarlierAt(Object sec) {
    return '他这次步行（第 $sec 秒）摇晃得比以前任何一次都多。摇晃检查是新功能，可能出错。这不是诊断。';
  }

  @override
  String swayNoteLast(Object n) {
    return '他这次步行摇晃得比之前 $n 次步行都多。摇晃检查是新功能，可能出错。这不是诊断。';
  }

  @override
  String swayNoteLastAt(Object sec, Object n) {
    return '他这次步行（第 $sec 秒）摇晃得比之前 $n 次步行都多。摇晃检查是新功能，可能出错。这不是诊断。';
  }

  @override
  String get fullStop => '。';

  @override
  String get sampleData => '示例数据';

  @override
  String get fallWhatToDo => '马上打电话或去看他，问他能不能自己起来、有没有受伤。';

  @override
  String get fallCall999 => '如果他起不来、受伤或没有回应：马上拨打 999。';

  @override
  String get noResult => '没有结果';

  @override
  String get usualRangeNotKnownYet => '平时范围还不知道';

  @override
  String fewStridesNote(int n) {
    return '这次只有 $n 个跨步，太少，不单独判断这次走路。这些数字只供参考；每天的结果会把当天所有走路合起来看。';
  }

  @override
  String fewDaysNote(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '这段时间只有 $n 天有数据。',
    );
    return '$_temp0';
  }
}
