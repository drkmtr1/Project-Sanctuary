(event `self.ReceiveTick`
  (params (DeltaSeconds :type "Float (single-precision)"))
  (if (`KismetMathLibrary.InRange_FloatFloat` (.z (`self.K2_GetActorLocation`)) -100000000.0 -1000.0)
    (bind _returnvalue (`GameplayStatics.GetCurrentLevelName` true))
    (`GameplayStatics.OpenLevel` (`KismetStringLibrary.Conv_StringToName` _returnvalue))))

(event `self.ReceiveBeginPlay`
  (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) 450.0)
  (bind controller (`GameplayStatics.GetPlayerController` 0))
  (set `PlayerController.bShowMouseCursor` controller false)
  (`WidgetBlueprintLibrary.SetInputMode_GameOnly` controller false))

(event `Key|R`
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (bind _returnvalue (`GameplayStatics.GetCurrentLevelName` true))
    (`GameplayStatics.OpenLevel` (`KismetStringLibrary.Conv_StringToName` _returnvalue))))

(event `Key|LeftShift`
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (if (`KismetMathLibrary.InRange_FloatFloat` (`CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`)) 601.0 2000.0)
      (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) 450.0)
      (else
        (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) 800.0)))))

(event `Key|Escape` :paused true
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (`GameplayStatics.SetGamePaused` (not (`GameplayStatics.IsGamePaused`)))))

(event `Key|Q` :paused true
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (`KismetSystemLibrary.QuitGame` :`SpecificPlayer` (`GameplayStatics.GetPlayerController` 0) :`QuitPreference` "Quit" :`bIgnorePlatformRestrictions` false)))

(event `EnhancedInput|/Game/Input/Actions/IA_MouseLook`
  (params (ActionValue :type "Vector2D Structure") (ElapsedSeconds :type "Float (double-precision)") (TriggeredSeconds :type "Float (double-precision)") (InputAction :type "InputAction Object Reference" :default "/Game/Input/Actions/IA_MouseLook.IA_MouseLook"))
  (:`Triggered`
    (`self.Aim` ActionValue_X ActionValue_Y)))

(event `EnhancedInput|/Game/Input/Actions/IA_Look`
  (params (ActionValue :type "Vector2D Structure") (ElapsedSeconds :type "Float (double-precision)") (TriggeredSeconds :type "Float (double-precision)") (InputAction :type "InputAction Object Reference" :default "/Game/Input/Actions/IA_Look.IA_Look"))
  (:`Triggered`
    (`self.Aim` ActionValue_X ActionValue_Y)))

(event `/Game/Input/Touch/BPI_TouchInterface.Secondary Thumbstick`
  (params (Axis :type "Vector2D Structure"))
  (`self.Aim` Axis_X Axis_Y))

(event `EnhancedInput|/Game/Input/Actions/IA_Move`
  (params (ActionValue :type "Vector2D Structure") (ElapsedSeconds :type "Float (double-precision)") (TriggeredSeconds :type "Float (double-precision)") (InputAction :type "InputAction Object Reference" :default "/Game/Input/Actions/IA_Move.IA_Move"))
  (:`Triggered`
    (`self.Move` ActionValue_X ActionValue_Y)))

(event `EnhancedInput|/Game/Input/Actions/IA_Jump`
  (params (ActionValue :type Boolean) (ElapsedSeconds :type "Float (double-precision)") (TriggeredSeconds :type "Float (double-precision)") (InputAction :type "InputAction Object Reference" :default "/Game/Input/Actions/IA_Jump.IA_Jump"))
  (:`Started`
    (`self.Jump` :!label _label))
  (:`Completed`
    (`self.StopJumping` :!label _label_2)))

(event `/Game/Input/Touch/BPI_TouchInterface.Touch Jump Start`
  (goto _label))

(event `/Game/Input/Touch/BPI_TouchInterface.Touch Jump End`
  (goto _label_2))

(event `/Game/Input/Touch/BPI_TouchInterface.Primary Thumbstick`
  (params (Axis :type "Vector2D Structure"))
  (`self.Move` Axis_X Axis_Y))

(event `Key|I` :paused true
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (bind widgets (`WidgetBlueprintLibrary.GetAllWidgetsOfClass` :`WidgetClass` "/Game/GeneratedLocal/UI/WBP_Information.WBP_Information_C" :`TopLevelOnly` true))
    (if (`KismetMathLibrary.Greater_IntInt` (`KismetArrayLibrary.Array_Length` widgets) 0)
      (`Widget.RemoveFromParent` (`|GetArrayItem` widgets 0))
      (else
        (bind panel (`|CreateWidget` :`Class` "/Game/GeneratedLocal/UI/WBP_Information.WBP_Information_C" :`OwningPlayer` (`GameplayStatics.GetPlayerController` 0)))
        (`UserWidget.AddToViewport` panel 0)))))



(event `Key|L`
  (params (Key :type "Key Structure"))
  (:`Pressed`
    (`self.K2_SetActorLocation` (117323.0 39530.0 400.0) false true)
    (`Controller.SetControlRotation` (`self.GetController`) (struct :`Yaw` 4.79))))

(event `InputAxis|KeyboardLookYaw`
  (params (AxisValue :type "Float (single-precision)"))
  (`self.AddControllerYawInput` (* (* AxisValue (`GameplayStatics.GetWorldDeltaSeconds`)) 36.0)))

(event `InputAxis|KeyboardLookPitch`
  (params (AxisValue :type "Float (single-precision)"))
  (`self.AddControllerPitchInput` (* (* AxisValue (`GameplayStatics.GetWorldDeltaSeconds`)) 36.0)))
