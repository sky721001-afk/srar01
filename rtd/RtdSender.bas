Attribute VB_Name = "RtdSender"
' 把元大 RTD 普通股報價每幾秒送到 Firebase，給網頁讀。只讀你的普通股活頁簿，不改它。
' 第一次：執行 SetupSheet，在「設定」頁 B2 貼上資料庫密鑰、B3 填普通股檔名，再執行 StartSend。
Option Explicit

Private Const VER As String = "v4"
Private stepName As String

Private nextRun As Date
Private running As Boolean
Private lastSent As Object        ' 代碼 -> 上次送出的內容
Private sentCount As Long, errCount As Long

Private Function Cfg(ByVal r As Long) As String
    Cfg = Trim$(CStr(ThisWorkbook.Worksheets("設定").Cells(r, 2).Value))
End Function

Private Sub SetStatus(ByVal msg As String)
    With ThisWorkbook.Worksheets("設定")
        .Range("B8").Value = Format$(Now, "hh:nn:ss") & "  [" & VER & "] " & msg
        .Range("B9").Value = sentCount
        .Range("B10").Value = errCount
    End With
End Sub

Public Sub SetupSheet()
    Dim ws As Worksheet
    On Error Resume Next
    Set ws = ThisWorkbook.Worksheets("設定")
    On Error GoTo 0
    If ws Is Nothing Then
        Set ws = ThisWorkbook.Worksheets.Add
        ws.Name = "設定"
    End If
    ws.Range("A1:A10").Value = Application.Transpose(Array("資料庫網址", "資料庫密鑰（自己貼，不要給別人）", _
        "普通股活頁簿檔名（含副檔名，留空自動找）", "每幾秒送一次", "開始時間", "結束時間", "", "狀態", "已送出次數", "錯誤次數"))
    ws.Range("B1:B3,B5:B6").NumberFormat = "@"
    If ws.Range("B1").Value = "" Then ws.Range("B1").Value = "https://srar01-live-default-rtdb.asia-southeast1.firebasedatabase.app"
    If ws.Range("B4").Value = "" Then ws.Range("B4").Value = 3
    If ws.Range("B5").Value = "" Then ws.Range("B5").Value = "08:30"
    If ws.Range("B6").Value = "" Then ws.Range("B6").Value = "13:35"
    ws.Columns("A").ColumnWidth = 30
    ws.Columns("B").ColumnWidth = 70
    MsgBox "設定頁建好了。請在 B2 貼上資料庫密鑰，B3 填普通股活頁簿的檔名（例如 普通股.xlsx），再執行 StartSend。"
End Sub

' 找出普通股表：B3 指定的活頁簿（空白就找所有開著的活頁簿），哪一頁前 5 列同時有「代碼/代號」和「成交價/Price」
Private cName As Long, cO As Long, cH As Long, cL As Long   ' 名稱、開盤、最高、最低（沒有也可以）

Private Function FindSheet(ByRef hdrRow As Long, ByRef cCode As Long, ByRef cP As Long, _
        ByRef cC As Long, ByRef cV As Long, ByRef cTV As Long, ByRef cType As Long) As Worksheet
    Dim wb As Workbook, ws As Worksheet, r As Long, c As Long, t As String, want As String
    want = LCase$(Cfg(3))
    For Each wb In Application.Workbooks
        If want = "" Or LCase$(wb.Name) = want Then
            For Each ws In wb.Worksheets
                If ws.Name <> "設定" Then
                    For r = 1 To 5
                        cCode = 0: cP = 0: cC = 0: cV = 0: cTV = 0: cType = 0: cName = 0: cO = 0: cH = 0: cL = 0
                        For c = 1 To 30
                            t = LCase$(Replace(Replace(Replace(CStr(ws.Cells(r, c).Value), " ", ""), vbLf, ""), vbCr, ""))
                            Select Case t
                                Case "代碼", "代號": cCode = c
                                Case "成交價", "price": cP = c
                                Case "漲幅", "changepercent": cC = c
                                Case "單量", "volume": cV = c
                                Case "總量", "cumulativevolume": cTV = c
                                Case "類型": cType = c
                                Case "名稱", "name": cName = c
                                Case "開盤", "開盤價", "open": cO = c
                                Case "最高", "最高價", "high": cH = c
                                Case "最低", "最低價", "low": cL = c
                            End Select
                        Next c
                        If cCode > 0 And cP > 0 Then hdrRow = r: Set FindSheet = ws: Exit Function
                    Next r
                End If
            Next ws
        End If
    Next wb
End Function

Private Function OpenBooks() As String
    Dim wb As Workbook
    For Each wb In Application.Workbooks
        OpenBooks = OpenBooks & IIf(OpenBooks = "", "", "、") & wb.Name
    Next wb
End Function

Private Function Num(ByVal v As Variant) As String
    If VarType(v) = vbDouble Or VarType(v) = vbLong Or VarType(v) = vbInteger Or VarType(v) = vbCurrency Then
        Num = Replace(CStr(Round(CDbl(v), 4)), ",", ".")
    Else
        Num = "null"           ' 無資料、檔數超限、空白都送空值
    End If
End Function

' 雲端資料庫的代碼只能有英文字母和數字（$ . # / [ ] 會讓整包被退回）
Private Function IsKey(ByVal k As String) As Boolean
    Dim i As Long
    If Len(k) = 0 Or Len(k) > 10 Then Exit Function
    For i = 1 To Len(k)
        If Not (Mid$(k, i, 1) Like "[A-Za-z0-9]") Then Exit Function
    Next i
    IsKey = True
End Function

Private Function JStr(ByVal v As Variant) As String
    JStr = """" & Replace(Replace(Trim$(CStr(v)), "\", ""), """", "") & """"
End Function

Private Function Post(ByVal json As String) As Boolean
    Dim http As Object
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    http.setTimeouts 3000, 3000, 5000, 5000
    http.Open "PATCH", Cfg(1) & "/live.json?auth=" & Cfg(2), False
    http.setRequestHeader "Content-Type", "application/json; charset=utf-8"
    http.send json
    Post = (http.Status = 200)
    If Not Post Then SetStatus "送出失敗 HTTP " & http.Status & " " & Left$(http.responseText, 120)
End Function

' 送一次：第一次送全部，之後只送有變動的股票，外加心跳時間
Public Sub SendOnce()
    Dim ws As Worksheet, hdr As Long, cCode As Long, cP As Long, cC As Long, cV As Long, cTV As Long, cType As Long
    Dim r As Long, lastRow As Long, code As String, item As String, parts As String, n As Long, rows As Long
    If lastSent Is Nothing Then Set lastSent = CreateObject("Scripting.Dictionary")
    On Error GoTo fail
    stepName = "找表"
    Set ws = FindSheet(hdr, cCode, cP, cC, cV, cTV, cType)
    If ws Is Nothing Then
        errCount = errCount + 1
        SetStatus "找不到普通股表。B3 要是普通股檔的檔名（或留空自動找），表頭要有 代碼 和 成交價。這個 Excel 裡開著的檔：" & OpenBooks()
        Exit Sub
    End If
    stepName = "讀表 " & ws.Name
    lastRow = ws.Cells(ws.Rows.Count, cCode).End(xlUp).Row
    If lastRow <= hdr Then SetStatus "表裡沒有資料列": Exit Sub
    Dim data As Variant: data = ws.Range(ws.Cells(1, 1), ws.Cells(lastRow, 30)).Value2
    For r = hdr + 1 To lastRow
        stepName = "第 " & r & " 列"
        code = Trim$(CStr(data(r, cCode)))
        If cType > 0 Then
            If Trim$(CStr(data(r, cType))) = "CB" Then GoTo nextRow     ' CB 不走 RTD
        End If
        If Left$(code, 1) = "$" Then
            ' 指數（例如 $TWT 加權）：送到 idx/TWT，給網頁大盤卡用
            code = Mid$(code, 2)
            If Not IsKey(code) Then GoTo nextRow
            item = "{""p"":" & Num(data(r, cP))
            If cC > 0 Then item = item & ",""c"":" & Num(data(r, cC))
            If cO > 0 Then item = item & ",""o"":" & Num(data(r, cO))
            If cH > 0 Then item = item & ",""h"":" & Num(data(r, cH))
            If cL > 0 Then item = item & ",""l"":" & Num(data(r, cL))
            If cName > 0 Then item = item & ",""n"":" & JStr(data(r, cName))
            item = item & "}"
            If lastSent.Exists("$" & code) Then
                If lastSent("$" & code) = item Then GoTo nextRow
            End If
            parts = parts & ",""idx/" & code & """:" & item
            lastSent("$" & code) = item
            n = n + 1
        ElseIf Len(code) >= 4 And Len(code) <= 6 And IsKey(code) Then
            rows = rows + 1
            item = "{""p"":" & Num(data(r, cP))
            If cC > 0 Then item = item & ",""c"":" & Num(data(r, cC))
            If cV > 0 Then item = item & ",""v"":" & Num(data(r, cV))
            If cTV > 0 Then item = item & ",""tv"":" & Num(data(r, cTV))
            item = item & "}"
            If lastSent.Exists(code) Then
                If lastSent(code) = item Then GoTo nextRow
            End If
            parts = parts & ",""stk/" & code & """:" & item
            lastSent(code) = item
            n = n + 1
        End If
nextRow:
    Next r
    stepName = "送出"
    If Post("{""hb/rtd"":{"".sv"":""timestamp""},""hb/rtdRows"":" & rows & parts & "}") Then
        sentCount = sentCount + 1
        SetStatus "送出 " & n & " 檔有變動，共 " & rows & " 檔（" & ws.Parent.Name & " / " & ws.Name & "）"
    Else
        errCount = errCount + 1
        lastSent.RemoveAll        ' 送失敗就下次全部重送
    End If
    Exit Sub
fail:
    errCount = errCount + 1
    SetStatus "錯誤（" & stepName & "）：" & Err.Description
End Sub

Public Sub StartSend()
    If Cfg(2) = "" Then MsgBox "請先在 設定 頁 B2 貼上資料庫密鑰。": Exit Sub
    Set lastSent = CreateObject("Scripting.Dictionary")
    running = True
    Tick
End Sub

Public Sub StopSend()
    running = False
    On Error Resume Next
    Application.OnTime nextRun, "'" & ThisWorkbook.Name & "'!Tick", , False
    SetStatus "已停止"
End Sub

Public Sub Tick()
    If Not running Then Exit Sub
    Dim t As String: t = Format$(Now, "hh:nn")
    If Weekday(Date, vbMonday) <= 5 And t >= Cfg(5) And t <= Cfg(6) Then
        SendOnce
    Else
        SetStatus "非盤中時間，等待中"
    End If
    nextRun = Now + TimeSerial(0, 0, Val(Cfg(4)))
    Application.OnTime nextRun, "'" & ThisWorkbook.Name & "'!Tick"
End Sub
