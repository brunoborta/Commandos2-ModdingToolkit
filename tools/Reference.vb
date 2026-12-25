Imports FileSystem
Imports System.IO
Imports System.Security.Cryptography
Module Reference
 Sub Main()
 For Each src In Directory.GetFiles("menus", "*.GRL")
 Dim a As New GRL(src)
 For k As Integer=0 To a.ImageCount-1
 Dim f=a.Image(k)
 Using b As New MemoryStream(), sha=SHA256.Create()
 For y As Integer=0 To f.Height-1
 For x As Integer=0 To f.Width-1
 Dim i=f.Rectangle(x,y)
 Dim c=If(i=-1,0,f.Palette.Color(i))
 b.WriteByte((c >> 16) And 255)
 b.WriteByte((c >> 8) And 255)
 b.WriteByte(c And 255)
 b.WriteByte(If(i=-1,CByte(0),CByte(255)))
 Next
 Next
 Console.WriteLine(Path.GetFileName(src) & " " & k & " " & BitConverter.ToString(sha.ComputeHash(b.ToArray())).Replace("-",""))
 End Using
 Next
 Next
 End Sub
End Module