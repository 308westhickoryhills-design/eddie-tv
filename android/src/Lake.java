package home.eddie.tv.pilot;

import android.content.Context;
import android.view.View;
import android.graphics.*;
import java.util.Random;

/** One static, resolution-independent dusk scene behind the launcher. */
final class Lake extends View {
    private final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
    Lake(Context c){super(c);setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);}
    private void color(int c){pen.setShader(null);pen.setColor(c);}
    private void gradient(Canvas c,int from,int to,int[] colors){
        pen.setShader(new LinearGradient(0,from,0,to,colors,null,Shader.TileMode.CLAMP));
        c.drawRect(0,from,1280,to,pen);pen.setShader(null);
    }
    private void fir(Canvas c,float x,float y,float height){
        c.drawRect(x-height*.022f,y-height*.60f,x+height*.022f,y,pen);
        Path tree=new Path();
        for(int i=0;i<4;i++){
            float top=y-height*(1-i*.16f), w=height*(.085f+i*.036f);
            tree.moveTo(x,top);tree.lineTo(x+w,top+height*.4f);tree.lineTo(x-w,top+height*.4f);tree.close();
        }
        c.drawPath(tree,pen);
    }
    protected void onDraw(Canvas c){
        c.save();c.scale(getWidth()/1280f,getHeight()/720f);
        color(0xff09141f);
        c.drawColor(0xff09141f);
        gradient(c,0,215,new int[]{0xff10253d,0xff20506a,0xffdf8b65,0xffffcd91});
        Random r=new Random(51);
        for(int i=0;i<60;i++){
            color(Color.argb(70+r.nextInt(90),235,249,255));
            c.drawCircle(r.nextInt(1280),r.nextInt(115),.5f+r.nextFloat()*.9f,pen);
        }
        color(0xffffe2a6);c.drawCircle(937,163,42,pen);
        gradient(c,215,375,new int[]{0xffefae80,0xff457486,0xff16334b,0xff09141f});
        for(int i=0;i<115;i++){
            float w=4+r.nextInt(67),x=937+r.nextInt(120)-60,y=216+r.nextInt(95);
            color(0x57ffe2a1);c.drawRect(x-w/2,y,x+w/2,y+1.3f,pen);
        }
        for(int band=0;band<3;band++){
            color(new int[]{0xff705563,0xff3d495e,0xff1a3547}[band]);
            Path land=new Path();land.moveTo(0,215);
            for(int i=0;i<=1280;i+=2){
                float y=(float)(168+band*17+14*Math.sin(i*.014+band)+10*Math.cos(i*.023+band)+4*Math.sin(i*.062)+r.nextDouble()*4);
                land.lineTo(i,Math.min(215,y));
            }
            land.lineTo(1280,215);land.close();c.drawPath(land,pen);
        }
        for(int i=0;i<115;i++){
            color(0x4085bed1);int x=r.nextInt(1280),y=220+r.nextInt(110);
            c.drawRect(x,y,x+r.nextInt(90)+6,y+1,pen);
        }
        color(0xff0d2534);
        for(int i=0;i<65;i++){
            float x=1100+r.nextInt(225),y=241+(x-1100)*.13f;
            fir(c,x,y,8+(x-1100)*(.1f+r.nextFloat()*.8f));
        }
        Path shore=new Path();shore.moveTo(1050,242);shore.lineTo(1280,230);shore.lineTo(1280,280);shore.close();c.drawPath(shore,pen);
        color(0xff0a1c2a);
        for(int i=0;i<25;i++)fir(c,560+r.nextInt(245),294,15+r.nextInt(55));
        Path near=new Path();near.moveTo(0,233);near.quadTo(820,258,870,307);near.lineTo(0,340);near.close();c.drawPath(near,pen);
        for(int i=0;i<5;i++){
            float x=760+i*24, y=106+9*(float)Math.sin(i);
            Path bird=new Path();bird.moveTo(x-10,y-4);bird.quadTo(x-2,y-4,x,y+1);bird.quadTo(x+3,y-4,x+10,y-4);bird.lineTo(x,y+4);bird.close();c.drawPath(bird,pen);
        }
        pen.setShader(new LinearGradient(0,0,905,0,new int[]{0xff09141f,0xe609141f,0x0009141f},new float[]{0,.42f,1},Shader.TileMode.CLAMP));
        c.drawRect(0,0,1280,375,pen);
        color(0xff09141f);gradient(c,264,376,new int[]{0x0009141f,0xff09141f});
        c.restore();
    }
}
